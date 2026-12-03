import json
import sys
import threading
import urllib.error
import urllib.request
from http.server import ThreadingHTTPServer
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "server"))

import eng_server  # noqa: E402

KEY = "k" * 64


def mistake(quote="I go", category="tense"):
    return {"quote": quote, "correction": "I went", "reason": "past", "category": category}


def fake_transcribe(folder):
    words = [{"word": w, "start": i * 0.5, "end": i * 0.5 + 0.4, "confidence": 0.9}
             for i, w in enumerate(["I", "go", "yesterday"])]
    (folder / "words.json").write_text(json.dumps({"duration": 1.5, "words": words}))
    (folder / "transcript.txt").write_text("header\nI go yesterday\n")


def fake_store(tmp_path, judge=lambda prompt, cwd: [mistake()]):
    store = eng_server.Store(tmp_path, judge)
    store.transcribe = fake_transcribe
    return store


def run(store, recording_id, track="english"):
    store.add(recording_id, b"audio", track)
    store.process(recording_id)
    return store.status(store.folder(recording_id))


def test_upload_is_processed_and_stored_once(tmp_path):
    store = fake_store(tmp_path)
    store.add("recording-1", b"audio")
    store.add("recording-1", b"audio")
    store.process("recording-1")
    store.process("recording-1")
    status = store.status(store.folder("recording-1"))
    assert status["state"] == "done"
    assert "I went" in status["review"]
    assert len(store.db.mistakes("english")) == 1
    assert len(list((tmp_path / "sessions").iterdir())) == 1
    session = store.db.dashboard("english")["sessions"][0]
    assert (session["words"], session["mistakes"]) == (3, 1)


def test_invented_quotes_and_unknown_categories_are_rejected(tmp_path):
    store = fake_store(tmp_path, lambda prompt, cwd: [
        mistake(), mistake(quote="he have"), mistake(quote="I g"), mistake(category="spelling"),
    ])
    run(store, "recording-2")
    assert [m["quote"] for m in store.db.mistakes("english")] == ["I go"]


def test_failed_review_keeps_transcript_and_can_be_retried(tmp_path):
    def broken(prompt, cwd):
        raise RuntimeError("no token")

    store = fake_store(tmp_path, broken)
    assert run(store, "recording-3")["state"] == "failed"
    assert (store.folder("recording-3") / "transcript.txt").exists()
    assert store.db.dashboard("english")["sessions"] == []

    store.judge = lambda prompt, cwd: []
    assert run(store, "recording-3")["review"] == "- none"


def test_interrupted_after_saving_does_not_ask_again(tmp_path):
    store = fake_store(tmp_path)
    run(store, "recording-4")
    store.set_status(store.folder("recording-4"), "checking")
    store.judge = None
    store.process("recording-4")
    assert "I went" in store.status(store.folder("recording-4"))["review"]


def test_tracks_stay_apart_and_dismissed_mistakes_leave_the_numbers(tmp_path):
    store = fake_store(tmp_path)
    run(store, "recording-5")
    run(store, "recording-6", "interview")
    assert len(store.db.mistakes("english")) == len(store.db.mistakes("interview")) == 1
    store.db.set_status(store.db.mistakes("english")[0]["id"], "dismissed")
    assert store.db.dashboard("english")["weak_areas"] == []
    assert store.db.dashboard("interview")["weak_areas"][0]["count"] == 1


def test_trend_appears_only_with_enough_sessions(tmp_path):
    store = fake_store(tmp_path)
    for n in range(10):
        store.judge = (lambda prompt, cwd: [mistake()]) if n < 5 else (lambda prompt, cwd: [])
        run(store, f"recording-t{n}")
        board = store.db.dashboard("english")
        if n == 8:
            assert board["weak_areas"][0]["recent"] is None
            assert board["sessions_needed_for_trend"] == 1
    area = board["weak_areas"][0]
    assert area["before"] > area["recent"] == 0


def test_http_needs_key_and_valid_id(tmp_path):
    store = fake_store(tmp_path)
    server = ThreadingHTTPServer(("127.0.0.1", 0), eng_server.handler(store, KEY))
    threading.Thread(target=server.serve_forever, daemon=True).start()
    base = f"http://127.0.0.1:{server.server_address[1]}"

    def call(path, data=None, key=KEY, recording_id="recording-4"):
        request = urllib.request.Request(
            base + path, data=data,
            headers={"Authorization": f"Bearer {key}", "X-Recording-Id": recording_id},
        )
        try:
            with urllib.request.urlopen(request, timeout=5) as response:
                return response.status, json.load(response)
        except urllib.error.HTTPError as error:
            return error.code, json.load(error)

    try:
        assert call("/sessions", b"audio", key="wrong")[0] == 401
        assert call("/sessions", b"audio", recording_id="../../etc")[0] == 400
        assert call("/sessions/recording-4")[0] == 404
        assert call("/sessions", b"audio")[0] == 202
        assert call("/sessions/recording-4") == (200, {"state": "queued"})
        store.process("recording-4")
        assert call("/dashboard?track=english")[1]["words"] == 3
        assert call("/dashboard?track=other")[0] == 400
        assert call("/mistakes", key="wrong")[0] == 401
        number = call("/mistakes")[1]["mistakes"][0]["id"]
        assert call(f"/mistakes/{number}", b'{"status": "gone"}')[0] == 400
        assert call(f"/mistakes/{number}", b"not json")[0] == 400
        assert call("/mistakes/999", b'{"status": "open"}')[0] == 404
        assert call(f"/mistakes/{number}", b'{"status": "dismissed"}') == (200, {"status": "dismissed"})
    finally:
        server.shutdown()
