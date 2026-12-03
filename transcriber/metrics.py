"""Fluency numbers from words.json, and progress.csv rebuilt from stored sessions."""

import csv
import json
from pathlib import Path

from transcriber.draft import (
    LOW_CONFIDENCE, PAUSE_COUNTED, PAUSE_TAGGED, is_filler, normalize,
    pause_before, speech_words,
)

COLUMNS = [
    "session", "topic", "model", "duration_s", "words", "wpm", "speaking_wpm",
    "words_between_pauses", "pauses_per_min", "avg_pause_s", "long_pauses",
    "fillers", "fillers_per_min", "repeats", "repeats_per_min", "low_confidence",
]


def compute(words: list[dict]) -> dict:
    """Rates use the time from the first spoken sound to the last one."""
    spoken = speech_words(words)
    plain = [w for w in spoken if not is_filler(w["word"])]
    gaps = [pause_before(a, b) for a, b in zip(spoken, spoken[1:])]
    pauses = [g for g in gaps if round(g, 2) >= PAUSE_COUNTED]
    span = spoken[-1]["end"] - spoken[0]["start"] if spoken else 0.0
    speaking = span - sum(pauses)
    fillers = len(spoken) - len(plain)
    # Fillers are skipped first, so "my um my" counts as a repeat.
    repeats = sum(
        normalize(a["word"]) == normalize(b["word"]) != "" for a, b in zip(plain, plain[1:])
    )

    def per_minute(count: float, seconds: float) -> float:
        return round(count / seconds * 60, 1) if seconds > 0 else 0.0

    return {
        "words": len(plain),
        "wpm": per_minute(len(plain), span),
        "speaking_wpm": per_minute(len(plain), speaking),
        "words_between_pauses": round(len(plain) / (len(pauses) + 1), 1),
        "pauses_per_min": per_minute(len(pauses), span),
        "avg_pause_s": round(sum(pauses) / len(pauses), 2) if pauses else 0.0,
        "long_pauses": sum(round(g, 2) >= PAUSE_TAGGED for g in pauses),
        "fillers": fillers,
        "fillers_per_min": per_minute(fillers, span),
        "repeats": repeats,
        "repeats_per_min": per_minute(repeats, span),
        "low_confidence": sum(
            w["confidence"] is not None and w["confidence"] < LOW_CONFIDENCE for w in plain
        ),
    }


def session_order(path: Path) -> tuple[str, int]:
    date, _, number = path.name.rpartition("-")
    return date, int(number) if number.isdigit() else 0


def write_progress(practice: Path) -> Path:
    """Rebuild progress.csv from every session, so thresholds stay consistent."""
    rows = []
    for folder in sorted((practice / "sessions").glob("*"), key=session_order):
        words_file = folder / "words.json"
        if not words_file.exists():
            continue
        data = json.loads(words_file.read_text())
        meta_file = folder / "meta.json"
        meta = json.loads(meta_file.read_text()) if meta_file.exists() else {}
        numbers = compute(data["words"])
        if not numbers["words"]:  # a failed recording must not enter the trends
            continue
        rows.append({
            "session": folder.name,
            "topic": meta.get("topic", ""),
            "model": f"{data['model']} {data.get('compute_type', '')}".strip(),
            "duration_s": round(data["duration"], 1),
            **numbers,
        })
    out = practice / "progress.csv"
    with out.open("w", newline="") as f:
        writer = csv.DictWriter(f, COLUMNS)
        writer.writeheader()
        writer.writerows(rows)
    return out
