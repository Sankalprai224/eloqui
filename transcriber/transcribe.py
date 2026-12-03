"""Transcribe an audio file on the CPU and write words.json.

Default: 8-bit turbo on CTranslate2, run with .venv-ct2/bin/python. The
float32 Transformers backend (.venv) runs out of memory with turbo.

This is the only module that knows about the model.
"""

import argparse
import json
from pathlib import Path


def transcribe(
    audio: Path,
    model_name: str = "turbo",
    backend: str = "ct2",
    compute_type: str = "int8",
) -> dict:
    from crisperwhisper import CrisperWhisperModel

    model = CrisperWhisperModel(
        model_name, backend=backend, device="cpu", compute_type=compute_type
    )
    result = model.transcribe(audio, mode="verbatim", word_confidence=True)
    return {
        "model": model_name,
        "backend": backend,
        "compute_type": compute_type,
        "duration": result.duration,
        "processing_time": result.processing_time,
        "words": [
            {
                "word": w.word,
                "start": w.start,
                "end": w.end,
                "confidence": w.probability,
            }
            for w in result.words or []
        ],
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("audio", type=Path)
    parser.add_argument("--model", default="turbo")
    parser.add_argument("--backend", default="ct2", choices=["transformers", "ct2"])
    parser.add_argument("--compute-type", default="int8", help="int8 needs --backend ct2")
    parser.add_argument("--out", type=Path, help="default: words.json next to the audio")
    args = parser.parse_args()

    data = transcribe(args.audio, args.model, args.backend, args.compute_type)
    out = args.out or args.audio.with_name("words.json")
    out.write_text(json.dumps(data, indent=1) + "\n")

    print(" ".join(w["word"].strip() for w in data["words"]))
    print(
        f"\n{len(data['words'])} words | audio {data['duration']:.1f}s | "
        f"transcribed in {data['processing_time']:.1f}s | wrote {out}"
    )


if __name__ == "__main__":
    main()
