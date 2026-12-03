# Eloqui

An Android app for practising spoken English and mock interviews, backed by **your
own server**. You speak; a model that keeps your errors transcribes it; Claude
points out the mistakes; the app tracks your progress.

- Chat with an English coach or a mock interviewer, by text or voice
- Practice recordings (checked and counted) and quick dictation (not counted)
- Progress charts, weak areas, revision cards, history, read aloud, many themes
- Optional automatic backup of your progress to your own private GitHub repository

    phone (Eloqui) --- Tailscale --- your server ( transcription + Claude )
                                          '--- your private GitHub repo (optional)

## Licence, please read

The code here is MIT-licensed. The speech model it downloads,
[CrisperWhisper 2.0 turbo](https://huggingface.co/nyralabs/CrisperWhisper2.0_turbo)
by nyra health, is **for non-commercial use only**, and so are the transcripts it
produces ([its licence](https://huggingface.co/nyralabs/CrisperWhisper2.0_turbo/blob/main/LICENSE.md)).

## What you need

| | |
|---|---|
| Phone | Android 13 or newer |
| Server | Ubuntu 24.04, x86-64, at least 2 GB RAM, about 20 GB disk (an EC2 `t3.small` works) |
| Tailscale | on the phone and the server, signed in to the same account |
| Claude | your own Claude subscription |
| GitHub | only for the optional backup |

Each person runs their own server. Costs (server, Claude plan) are your own.

## 1. Set up the server

Connect to your server over SSH, then:

```bash
# Tailscale
curl -fsSL https://tailscale.com/install.sh | sh
sudo tailscale up

# Claude Code, and a token for it
curl -fsSL https://claude.ai/install.sh | bash
~/.local/bin/claude setup-token          # open the link, approve, copy the token
read -rsp 'Token: ' T; echo
(umask 077; echo "export CLAUDE_CODE_OAUTH_TOKEN=$T" > ~/.claude-token); unset T

# Eloqui
git clone https://github.com/Sankalprai224/eloqui.git
cd eloqui
server/install.sh
```

The installer asks you to accept the model's licence, downloads and converts the
model (this can take a long while, and adds swap space on small servers), creates
a locked-down user for the chat and starts the service. At the end it prints your
server address. Show your key with `cut -d= -f2 ~/.eng-key`.

Do **not** open any port to the internet; the server listens only on its Tailscale
address.

## 2. Install the app

Download `eloqui.apk` from this repository's **Releases** page on your phone, open
it and allow the install. Turn Tailscale on, open Eloqui, and enter your server
address (`100.x.y.z:8765`) and key.

## 3. Optional: back up your progress to GitHub

1. Create a **private** repository on GitHub, for example `eloqui-progress`.
2. On the server: `~/eloqui/server/setup-sync.sh` prints a deploy key. Add it under
   the repository's *Settings > Deploy keys* with **write access**.
3. On the server: `~/eloqui/server/setup-sync.sh yourname/eloqui-progress`

Only text is sent, into `english/` and `interview/`. The server refuses to push to
a public repository.

## Choosing the model

Eloqui works with **Claude only**, through Claude Code on your server, using your
own token. The default model is Sonnet. To use another Claude model:

```bash
echo 'ELOQUI_MODEL=opus' > ~/.eloqui.conf
systemctl --user restart eng
```

Bigger models use up your plan's limits faster.

Other AI tools are not supported. Everything specific to Claude Code is in
`server/ai.py` (with the chat's limits in `server/chat.sh`); a connector for
another tool must keep the same limits: no commands, and no access outside the
chat user's folder. The app needs no change.

## Privacy and safety

- Recordings stay on your server. Transcripts and chats go to Anthropic (Claude);
  check the model-training setting in your Claude privacy settings.
- "Quick talk" uses the phone's on-device recogniser. "Online" reading voices send
  the reply text to Google.
- The chat runs as the user `prep`, which has no sudo and can only read and edit
  its own folder. The server's own user is allowed to act as `prep`.
- The app accepts plain `http` only for Tailscale addresses.
- Anyone with your server key and access to your tailnet can use your server.
  To change it, delete `~/.eng-key` and run the installer again.

## Updating, logs, removing

```bash
cd ~/eloqui && git pull && server/install.sh      # update (also after a new Claude token)
journalctl --user -u eng                          # logs
systemctl --user disable --now eng                # stop it
```

Your data is in `~/eng-data/`. Transcribing takes longer than the recording on a
small server (about two minutes for 90 seconds on a `t3.small`).

## Building the app yourself

Needs JDK 17+, Node 20.19+, and an Android SDK with platform 35 and build-tools
35.0.0.

```bash
ANDROID_HOME=~/Android/Sdk app/build.sh          # app/build/eloqui.apk
(cd app/web && npm ci && npm run dev)            # screens with made-up data, in a browser
python3 -m venv .venv && .venv/bin/pip install -r requirements-dev.txt
.venv/bin/pip install -r server/requirements.txt && .venv/bin/python -m pytest -q tests
```

## Status

A personal project, tested on one phone (Samsung, Android 16) and one server
(`t3.small`). The one-step installer is new; please report what breaks.
