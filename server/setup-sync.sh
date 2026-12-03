#!/usr/bin/env bash
# Run on the server, as the user who ran install.sh.
#   setup-sync.sh               make the deploy key and print its public half
#   setup-sync.sh owner/name    back up to that private GitHub repository
set -euo pipefail
umask 077
key=$HOME/.ssh/prep_deploy
[ -f "$key" ] || ssh-keygen -q -t ed25519 -N '' -C prep-server -f "$key"
# GitHub's host keys, fetched over verified HTTPS rather than trusted on first use
curl -fsS -m 30 https://api.github.com/meta |
    python3 -c 'import json,sys; [print("github.com", k) for k in json.load(sys.stdin)["ssh_keys"]]' \
    > "$HOME/.ssh/prep_known_hosts"

if [ $# -eq 0 ]; then
    echo "Add this as a deploy key, with write access, to your private repository:"
    cat "$key.pub"
    exit 0
fi
[[ $1 =~ ^[A-Za-z0-9-]+/[A-Za-z0-9._-]+$ ]] || { echo "give it as owner/name" >&2; exit 1; }
echo "PREP_REPO=git@github.com:$1.git" > "$HOME/.eng-sync"
XDG_RUNTIME_DIR=/run/user/$(id -u) systemctl --user restart eng.service
echo "Saved. The first backup runs within a minute."
