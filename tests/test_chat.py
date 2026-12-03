import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "server"))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import chat  # noqa: E402
from test_server import fake_store, mistake  # noqa: E402


class Claude:
    def __init__(self):
        self.calls = []
        self.broken = False

    def __call__(self, prompt, session, track, on_text):
        self.calls.append((prompt, session, track))
        if self.broken:
            raise RuntimeError("no token")
        on_text("Hello")
        return "session-1"


def make(tmp_path):
    store, claude, written = fake_store(tmp_path), Claude(), []
    return store, claude, written, chat.Chats(store, claude, lambda track, text: written.append(text))


def held(store, recording_id):
    store.add(recording_id, b"audio", "english", True)
    store.process(recording_id)
    return store.status(store.folder(recording_id))


def test_chat_continues_one_claude_session(tmp_path):
    store, claude, written, chats = make(tmp_path)
    chats.send("english", "hi")
    chats.run_one()
    chats.send("english", "again")
    chats.run_one()
    assert [c[1] for c in claude.calls] == [None, "session-1"]
    assert len(written) == 1
    assert [m["text"] for m in chats.view("english")["messages"]] == ["hi", "Hello", "again", "Hello"]
    assert chats.view("interview")["messages"] == []


def test_recording_waits_then_original_transcript_is_scored(tmp_path):
    store, claude, written, chats = make(tmp_path)
    status = held(store, "recording-h1")
    assert status == {"state": "ready", "transcript": "I go yesterday"}
    assert store.db.mistakes("english") == []
    assert chats.send("english", "I went yesterday (edited)", "recording-h1")[0] == 202
    assert chats.send("english", "twice", "recording-h1")[0] == 409
    chats.run_one()
    assert [m["quote"] for m in store.db.mistakes("english")] == ["I go"]
    assert "(edited)" in claude.calls[0][0] and "I go" in claude.calls[0][0]
    assert not store.discard("recording-h1")


def test_failed_check_leaves_the_recording_waiting_and_discard_removes_it(tmp_path):
    store, claude, written, chats = make(tmp_path)
    held(store, "recording-h2")

    def broken(prompt, cwd):
        raise RuntimeError("no token")

    store.judge = broken
    chats.send("english", "hello", "recording-h2")
    chats.run_one()
    assert chats.view("english")["messages"][-1]["state"] == "failed"
    assert store.status(store.folder("recording-h2"))["state"] == "ready"
    store.resume()
    assert store.status(store.folder("recording-h2"))["state"] == "ready"
    assert store.discard("recording-h2")
    assert store.folder("recording-h2") is None
    store.process("recording-h2")  # still queued from the upload: must be harmless


def test_ending_or_idling_saves_notes_and_starts_afresh(tmp_path):
    store, claude, written, chats = make(tmp_path)
    chats.send("english", "hi")
    chats.close_idle(at=10**12)  # a pending reply keeps the chat open
    assert chats.view("english")["chat"] is not None
    chats.run_one()
    chats.close_idle()
    assert chats.view("english")["chat"] is not None
    chats.close_idle(at=10**12)
    assert chats.view("english")["chat"] is None
    chats.run_one()
    assert "STATE.md" in claude.calls[-1][0] and claude.calls[-1][1] == "session-1"
    chats.send("english", "new")
    chats.run_one()
    assert claude.calls[-1][1] is None


def test_interviewer_is_a_separate_chat_with_its_own_role(tmp_path):
    store, claude, written, chats = make(tmp_path)
    chats.send("english", "hi")
    chats.send("interview", "hello")
    chats.run_one()
    chats.run_one()
    assert [c[2] for c in claude.calls] == ["english", "interview"]
    assert chats.view("english")["chat"] != chats.view("interview")["chat"]
    assert "mock interviewer" in chat.system_prompt("interview")
    assert "interview/STATE.md" in chat.system_prompt("interview")


def test_history_lists_chats_and_an_old_one_can_be_continued(tmp_path):
    store, claude, written, chats = make(tmp_path)
    chats.send("english", "first topic")
    chats.run_one()
    first = chats.view("english")["chat"]
    chats.close("english")
    chats.run_one()  # its notes
    chats.send("english", "second topic")
    chats.run_one()
    assert [c["title"] for c in chats.history("english")] == ["second topic", "first topic"]
    assert chats.reopen("interview", first)[0] == 404
    assert chats.reopen("english", first)[0] == 200
    chats.run_one()  # notes of the one that was open
    assert chats.view("english")["messages"][0]["text"] == "first topic"
    chats.close("english")  # nothing new was said, so no notes call
    assert chats.jobs.empty()


def test_a_forgotten_claude_chat_starts_over_with_what_was_said(tmp_path):
    store, claude, written, chats = make(tmp_path)
    chats.send("english", "remember pineapples")
    chats.run_one()

    def forgets(prompt, session, track, on_text):
        if session:
            raise RuntimeError("claude failed (1): No conversation found with session ID")
        claude.calls.append((prompt, session, track))
        on_text("ok")
        return "session-2"

    chats.runner = forgets
    chats.send("english", "go on")
    chats.run_one()
    assert "remember pineapples" in claude.calls[-1][0]
    assert chats.view("english")["messages"][-1]["state"] == "done"


def test_history_titles_drop_transcript_marks():
    assert chat.title("Okay, [pause 2.0s] I am [um] here(?) now") == "Okay, I am here now"
