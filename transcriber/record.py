"""Record from the digital microphone until Enter, and check for clipping."""

import array
import os
import signal
import subprocess
import wave
from pathlib import Path

CLIP_WARNING = 0.0005  # share of samples at full scale


def find_mic() -> str:
    if os.environ.get("MIC"):
        return os.environ["MIC"]
    listing = subprocess.run(
        ["pactl", "list", "short", "sources"], capture_output=True, text=True, check=True
    ).stdout
    for line in listing.splitlines():
        fields = line.split()
        if len(fields) > 1 and "Mic1__source" in fields[1]:
            return fields[1]
    raise SystemExit("Digital microphone not found; set MIC=<source name>.")


def record(out: Path) -> None:
    mic = find_mic()
    process = subprocess.Popen(
        ["pw-record", "--target", mic, "--rate", "16000", "--channels", "1", str(out)]
    )
    try:
        input(">>> Recording. Press Enter to stop. ")
    finally:
        process.send_signal(signal.SIGINT)
        process.wait(timeout=10)
    if not out.exists() or out.stat().st_size <= 44:
        raise SystemExit("Nothing was recorded. Check the microphone.")


def clipped_share(path: Path) -> float:
    """Share of full-scale samples in a 16-bit WAV file."""
    with wave.open(str(path)) as f:
        samples = array.array("h", f.readframes(f.getnframes()))
    if not samples:
        return 0.0
    return sum(s >= 32767 or s <= -32767 for s in samples) / len(samples)
