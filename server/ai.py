"""Everything that depends on the AI tool, which is Claude Code. To support another
tool, provide these two functions; the rest of the server only uses them.

    structured(prompt, schema, cwd) -> dict   one answer matching a JSON schema,
                                              with no tools and no memory
    stream(prompt, session, system, on_text) -> session
                                              one chat reply; on_text gets the text
                                              so far; the returned session id
                                              continues the chat. The tool must not
                                              be able to run commands or leave the
                                              chat user's folder.

The model is ELOQUI_MODEL (default "sonnet"), any name `claude --model` accepts.
"""

import json
import os
import re
import subprocess
from pathlib import Path

TIMEOUT = 300
CHAT = ["sudo", "-n", "-u", "prep", "/opt/claude/chat.sh"]  # chat.sh holds the limits


def model() -> str:
    name = os.environ.get("ELOQUI_MODEL") or "sonnet"
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._\[\]-]{0,63}", name):
        raise RuntimeError(f"ELOQUI_MODEL is not a model name: {name!r}")
    return name


def structured(prompt: str, schema: dict, cwd: Path) -> dict:
    cwd.mkdir(parents=True, exist_ok=True)  # empty: no project files or settings
    done = subprocess.run(
        ["claude", "-p", "--tools", "", "--model", model(), "--output-format", "json",
         "--json-schema", json.dumps(schema)],
        input=prompt, cwd=cwd, capture_output=True, text=True, timeout=TIMEOUT,
    )
    try:
        reply = json.loads(done.stdout)
        if done.returncode == 0 and not reply.get("is_error"):
            return dict(reply["structured_output"])
    except (ValueError, KeyError, TypeError):
        pass
    raise RuntimeError(f"claude failed ({done.returncode}): {(done.stderr or done.stdout)[-500:]}")


def stream(prompt: str, session: str | None, system: str, on_text) -> str:
    command = [*CHAT, "--model", model(), "--append-system-prompt", system]
    if session:
        command += ["--resume", session]
    process = subprocess.Popen(
        command, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True
    )
    process.stdin.write(prompt)
    process.stdin.close()
    text, noise, result = "", [], None
    for line in process.stdout:
        try:
            event = json.loads(line)
        except ValueError:
            noise.append(line)
            continue
        if event.get("type") == "stream_event":
            inner = event["event"]
            if inner.get("type") == "content_block_start" and text and inner["content_block"]["type"] == "text":
                text += "\n\n"
            elif inner.get("type") == "content_block_delta" and inner["delta"].get("type") == "text_delta":
                text += inner["delta"]["text"]
                on_text(text)
        elif event.get("type") == "result":
            result = event
    process.wait()
    if result is None or result.get("is_error"):
        detail = (result or {}).get("result") or "".join(noise)
        raise RuntimeError(f"claude failed ({process.returncode}): {str(detail)[-500:]}")
    on_text(text or str(result.get("result", "")))
    return result["session_id"]
