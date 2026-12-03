"""Turn words.json data into the compact draft. Plain logic, no model."""

import re

PAUSE_COUNTED = 0.25  # seconds: shortest gap counted as a pause
PAUSE_TAGGED = 1.0  # seconds: shortest gap written into the draft
LOW_CONFIDENCE = 0.5
FILLERS = {"um", "uh"}


def normalize(word: str) -> str:
    return re.sub(r"[^\w']", "", word.lower())


def is_filler(word: str) -> bool:
    return word.strip().startswith("[") and normalize(word) in FILLERS


def speech_words(words: list[dict]) -> list[dict]:
    """Words and fillers; other bracketed sounds such as [lipsmack] are dropped."""
    return [
        w for w in words
        if w["word"].strip() and (not w["word"].strip().startswith("[") or is_filler(w["word"]))
    ]


def pause_before(previous: dict, word: dict) -> float:
    return max(word["start"] - previous["end"], 0.0)


def body(words: list[dict]) -> str:
    out, previous = [], None
    for w in speech_words(words):
        if previous:
            gap = pause_before(previous, w)
            if round(gap, 2) >= PAUSE_TAGGED:
                out.append(f"[pause {gap:.1f}s]")
        text = w["word"].strip()
        if is_filler(text):
            text = f"[{normalize(text)}]"
        elif w["confidence"] is not None and w["confidence"] < LOW_CONFIDENCE:
            text += "(?)"
        out.append(text)
        previous = w
    return " ".join(out)


def header(topic: str, model: str, duration: float, m: dict) -> str:
    return (
        f"topic: {topic or '-'} | {duration:.0f}s | {m['wpm']:.0f} wpm | "
        f"long pauses: {m['long_pauses']} | fillers: {m['fillers']} | model: {model}"
    )


def draft(topic: str, data: dict, metrics: dict) -> str:
    model = f"{data['model']} {data.get('compute_type', '')}".strip()
    return f"{header(topic, model, data['duration'], metrics)}\n{body(data['words'])}\n"
