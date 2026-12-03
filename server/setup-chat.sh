#!/usr/bin/env bash
# Creates the locked-down chat user. Called by install.sh. Safe to repeat.
set -euo pipefail
cd "$(dirname "$(readlink -f "$0")")"
id prep >/dev/null 2>&1 || sudo useradd -m -s /bin/bash prep
sudo chmod 750 /home/prep
sudo install -D -m 755 "$(readlink -f "$HOME/.local/bin/claude")" /opt/claude/claude
sudo install -o root -g root -m 755 chat.sh /opt/claude/chat.sh
sudo install -o prep -g prep -m 600 "$HOME/.claude-token" /home/prep/.claude-token
sudo -u prep mkdir -p /home/prep/prep/english /home/prep/prep/interview
