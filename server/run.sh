#!/usr/bin/env bash
# Started by eng.service on the server.
set -euo pipefail
cd "$(dirname "$(readlink -f "$0")")/.."
[ -f "$HOME/.claude-token" ] && . "$HOME/.claude-token"
. "$HOME/.eng-key"
export ENG_KEY
if [ -f "$HOME/.eloqui.conf" ]; then
    set -a; . "$HOME/.eloqui.conf"; set +a   # for example: ELOQUI_MODEL=opus
fi
if [ -f "$HOME/.eng-sync" ]; then
    . "$HOME/.eng-sync"
    export PREP_REPO
    export GIT_SSH_COMMAND="ssh -i $HOME/.ssh/prep_deploy -o IdentitiesOnly=yes -o UserKnownHostsFile=$HOME/.ssh/prep_known_hosts -o StrictHostKeyChecking=yes -o BatchMode=yes"
fi
export ENG_HOST=$(tailscale ip -4 | head -1)
export PRACTICE_DIR=$HOME/eng-data
export PATH=$HOME/.local/bin:$PATH PYTHONPATH=$PWD:$PWD/server PYTHONUNBUFFERED=1
exec .venv-ct2/bin/python server/eng_server.py
