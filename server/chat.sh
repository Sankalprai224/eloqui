#!/bin/sh
# Installed root-owned as /opt/claude/chat.sh and run as the user prep.
export HOME=/home/prep
cd /home/prep/prep || exit 1
. /home/prep/.claude-token
exec timeout 300 /opt/claude/claude -p --model sonnet --tools "Read,Edit,Write" \
    --permission-mode acceptEdits --setting-sources "" --strict-mcp-config \
    --output-format stream-json --verbose --include-partial-messages "$@"
