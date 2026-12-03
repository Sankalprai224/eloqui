import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "server"))

import ai  # noqa: E402


def fake_tool(tmp_path, lines):
    script = tmp_path / "claude"
    script.write_text("#!/bin/sh\ncat >/dev/null\necho \"$@\" > " + str(tmp_path / "args") + "\n"
                      + "".join(f"echo '{json.dumps(line)}'\n" for line in lines))
    script.chmod(0o755)
    return script


def test_structured_answer_uses_the_chosen_model(tmp_path, monkeypatch):
    fake_tool(tmp_path, [{"is_error": False, "structured_output": {"mistakes": []}}])
    monkeypatch.setenv("PATH", f"{tmp_path}:/usr/bin:/bin")
    monkeypatch.setenv("ELOQUI_MODEL", "opus")
    assert ai.structured("p", {}, tmp_path / "empty") == {"mistakes": []}
    assert "--model opus" in (tmp_path / "args").read_text()


def test_stream_collects_text_and_returns_the_session(tmp_path, monkeypatch):
    def delta(text):
        return {"type": "stream_event", "event": {"type": "content_block_delta",
                                                  "delta": {"type": "text_delta", "text": text}}}

    tool = fake_tool(tmp_path, [delta("Hel"), delta("lo"), {"type": "result", "session_id": "s1"}])
    monkeypatch.setattr(ai, "CHAT", [str(tool)])
    seen = []
    assert ai.stream("p", "s0", "system", seen.append) == "s1"
    assert seen[-1] == "Hello"
    args = (tmp_path / "args").read_text()
    assert "--model sonnet" in args and "--resume s0" in args


def test_a_bad_model_name_and_a_failed_run_are_reported(tmp_path, monkeypatch):
    monkeypatch.setenv("ELOQUI_MODEL", "--dangerous")
    with pytest.raises(RuntimeError, match="not a model name"):
        ai.model()
    monkeypatch.delenv("ELOQUI_MODEL")
    tool = fake_tool(tmp_path, [{"type": "result", "is_error": True, "result": "no token"}])
    monkeypatch.setattr(ai, "CHAT", [str(tool)])
    with pytest.raises(RuntimeError, match="no token"):
        ai.stream("p", None, "system", lambda text: None)
