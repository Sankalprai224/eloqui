import csv
import json
import wave

from transcriber import cli, draft, metrics, record


def w(word, start, end, confidence=0.9):
    return {"word": word, "start": start, "end": end, "confidence": confidence}


WORDS = [
    w("I", 1.0, 1.2),
    w("[UM]", 1.3, 1.5, 0.3),
    w("I", 1.6, 1.8),
    w("[lipsmack]", 2.0, 2.1),
    w("go", 3.6, 3.8),
    w("home.", 4.1, 4.4, 0.2),
]


def test_draft_body():
    assert draft.body(WORDS) == "I [um] I [pause 1.8s] go home.(?)"


def test_metrics():
    m = metrics.compute(WORDS)
    assert (m["words"], m["fillers"], m["repeats"], m["long_pauses"]) == (4, 1, 1, 1)
    assert m["wpm"] == 70.6  # 4 words over 3.4 s
    assert m["speaking_wpm"] == 184.6  # pauses of 1.8 s and 0.3 s removed
    assert m["words_between_pauses"] == 1.3
    assert m["avg_pause_s"] == 1.05
    assert m["low_confidence"] == 1


def test_metrics_without_speech():
    m = metrics.compute([])
    assert (m["words"], m["wpm"], m["speaking_wpm"]) == (0, 0.0, 0.0)
    assert draft.body([]) == ""


def write_wav(path, value=100):
    with wave.open(str(path), "wb") as f:
        f.setnchannels(1)
        f.setsampwidth(2)
        f.setframerate(16000)
        f.writeframes(value.to_bytes(2, "little", signed=True) * 16000)


def test_clipped_share(tmp_path):
    write_wav(tmp_path / "a.wav", 32767)
    assert record.clipped_share(tmp_path / "a.wav") == 1.0


def test_process_makes_session_folder(tmp_path, monkeypatch):
    def fake(audio, out):
        out.write_text(json.dumps(
            {"model": "turbo", "compute_type": "int8", "duration": 5.0, "words": WORDS}))

    monkeypatch.setattr(cli, "run_transcription", fake)
    monkeypatch.setenv("PRACTICE_DIR", str(tmp_path / "practice"))
    write_wav(tmp_path / "in.wav")
    for _ in range(2):
        cli.main(["process", str(tmp_path / "in.wav"), "--topic", "weekend"])

    sessions = sorted((tmp_path / "practice" / "sessions").iterdir())
    assert [s.name[-2:] for s in sessions] == ["-1", "-2"]
    text = (sessions[0] / "transcript.txt").read_text()
    assert text.startswith("topic: weekend | 5s | 71 wpm | long pauses: 1 | fillers: 1 | model: turbo int8")
    rows = list(csv.DictReader((tmp_path / "practice" / "progress.csv").open()))
    assert len(rows) == 2 and rows[0]["topic"] == "weekend"


def test_progress_skips_sessions_without_speech(tmp_path):
    folder = cli.new_session(tmp_path, "2026-01-01")
    (folder / "words.json").write_text(
        json.dumps({"model": "turbo", "duration": 5.0, "words": []}))
    assert list(csv.DictReader(metrics.write_progress(tmp_path).open())) == []
