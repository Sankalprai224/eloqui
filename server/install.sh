#!/usr/bin/env bash
# Set up the Eloqui server on Ubuntu 24.04. Run from the cloned repository, as your
# normal user (not root). Safe to run again, for example after `git pull`.
set -euo pipefail
cd "$(dirname "$(readlink -f "$0")")/.."
root=$PWD
fail() { echo "ERROR: $*" >&2; exit 1; }

[ "$(id -u)" -ne 0 ] || fail "run this as your normal user, not root"
command -v tailscale >/dev/null && address=$(tailscale ip -4 2>/dev/null | head -1) && [ -n "$address" ] ||
    fail "install Tailscale and run 'sudo tailscale up' first"
[ -x "$HOME/.local/bin/claude" ] || fail "install Claude Code first (see README)"
[ -s "$HOME/.claude-token" ] || fail "save your token in ~/.claude-token first (see README)"

echo "== system packages"
sudo apt-get update -qq
sudo apt-get install -y -qq python3-venv ffmpeg git curl openssl

model=$(compgen -G "$HOME/.cache/crisperwhisper/*turbo_int8*" || true)
echo "== Python packages"
[ -d .venv-ct2 ] || python3 -m venv .venv-ct2
.venv-ct2/bin/pip install -q -r server/requirements.txt

if [ -z "$model" ]; then
    cat <<'NOTE'

The speech model (CrisperWhisper 2.0 turbo, by nyra health) is licensed for
NON-COMMERCIAL use only, including the transcripts it produces:
https://huggingface.co/nyralabs/CrisperWhisper2.0_turbo/blob/main/LICENSE.md
NOTE
    read -rp "Type 'agree' to download it under that licence: " answer
    [ "$answer" = agree ] || fail "the model was not downloaded"
    free=$(df --output=avail -BG "$HOME" | tail -1 | tr -dc 0-9)
    [ "$free" -ge 12 ] || fail "about 12 GB of free disk is needed (you have ${free} GB)"
    # converting the model once needs more memory than a small server has
    total=$(awk '/MemTotal|SwapTotal/ {s += $2} END {print int(s / 1024)}' /proc/meminfo)
    if [ "$total" -lt 5500 ]; then
        echo "== adding 4 GB of swap"
        sudo fallocate -l 4G /swapfile-eloqui && sudo chmod 600 /swapfile-eloqui
        sudo mkswap -q /swapfile-eloqui && sudo swapon /swapfile-eloqui
        echo '/swapfile-eloqui none swap sw 0 0' | sudo tee -a /etc/fstab >/dev/null
    fi
    echo "== downloading and converting the model (takes a while)"
    python3 -m venv .venv-convert
    .venv-convert/bin/pip install -q torch==2.15.0 --index-url https://download.pytorch.org/whl/cpu
    .venv-convert/bin/pip install -q -r server/requirements.txt transformers==5.24.1
    .venv-convert/bin/python -c 'from crisperwhisper import CrisperWhisperModel
CrisperWhisperModel("turbo", backend="ct2", device="cpu", compute_type="int8")'
    rm -rf .venv-convert
fi

echo "== chat user, key and service"
[ -f "$HOME/.eng-key" ] || (umask 077; echo "ENG_KEY=$(openssl rand -hex 32)" > "$HOME/.eng-key")
# the server may act as the powerless user `prep`, which runs the chat
rule=$(mktemp)
echo "$USER ALL=(prep) NOPASSWD: ALL" > "$rule"
bash server/setup-chat.sh
sudo visudo -cqf "$rule" && sudo install -m 440 -o root -g root "$rule" /etc/sudoers.d/eloqui
rm -f "$rule"
chmod +x server/run.sh
mkdir -p "$HOME/.config/systemd/user"
sed "s|@ROOT@|$root|" server/eng.service > "$HOME/.config/systemd/user/eng.service"
sudo loginctl enable-linger "$USER"
export XDG_RUNTIME_DIR=/run/user/$(id -u)
systemctl --user daemon-reload
systemctl --user enable -q eng.service
systemctl --user restart eng.service
sleep 5
systemctl --user is-active --quiet eng.service || fail "the service did not start: journalctl --user -u eng"

cat <<DONE

Eloqui is running.
  Server address for the app:  $address:8765
  Server key (keep it secret): run   cut -d= -f2 ~/.eng-key
DONE
