"""practice record | practice process FILE: one command, one session folder."""

import argparse
import datetime
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

from transcriber import draft, metrics, record

ROOT = Path(__file__).resolve().parents[1]
MEMORY_CAP = "6G"


def practice_dir() -> Path:
    return Path(os.environ.get("PRACTICE_DIR") or ROOT / "data" / "practice")


def new_session(practice: Path, today: str | None = None) -> Path:
    today = today or datetime.date.today().isoformat()
    sessions = practice / "sessions"
    sessions.mkdir(parents=True, exist_ok=True)
    taken = [metrics.session_order(p)[1] for p in sessions.glob(f"{today}-*")]
    folder = sessions / f"{today}-{max(taken, default=0) + 1}"
    folder.mkdir()
    return folder


def run_transcription(audio: Path, out: Path) -> None:
    """Run the model in its own process, memory-capped so only it can be killed."""
    command = [sys.executable, "-m", "transcriber.transcribe", str(audio), "--out", str(out)]
    if shutil.which("systemd-run"):
        command = [
            "systemd-run", "--user", "--scope", "-q",
            "-p", f"MemoryMax={MEMORY_CAP}", "-p", "MemorySwapMax=0", *command,
        ]
    env = {**os.environ, "HF_HUB_OFFLINE": "1", "PYTHONPATH": str(ROOT)}
    log = out.with_name("transcribe.log")
    with log.open("w") as f:
        code = subprocess.run(command, env=env, stdout=subprocess.DEVNULL, stderr=f).returncode
    if code != 0:
        tail = "\n".join(log.read_text().splitlines()[-15:])
        hint = f" (killed: probably over the {MEMORY_CAP} memory cap)" if code in (-9, 137) else ""
        raise SystemExit(
            f"{tail}\nTranscription failed with code {code}{hint}. The audio is kept; "
            f"retry with: ./practice process {audio}"
        )


def finish(folder: Path, topic: str) -> None:
    audio = folder / "audio.wav"
    share = record.clipped_share(audio)
    if share > record.CLIP_WARNING:
        print(f"Warning: the recording clips ({share:.2%} of samples at full scale). "
              "Move away from the mic or lower its level.")
    meta = {"topic": topic, "created": datetime.datetime.now().isoformat(timespec="seconds")}
    (folder / "meta.json").write_text(json.dumps(meta, indent=1) + "\n")

    print("Transcribing...")
    run_transcription(audio, folder / "words.json")
    data = json.loads((folder / "words.json").read_text())
    numbers = metrics.compute(data["words"])
    text = draft.draft(topic, data, numbers)
    (folder / "transcript.txt").write_text(text)
    metrics.write_progress(folder.parent.parent)
    print(f"\n{text}\nSaved {folder}")
    if not numbers["words"]:
        print(f"Warning: no speech was recognised; this session is left out of progress.csv. "
              f"Listen to the recording: pw-play {audio}")


def cmd_record(args: argparse.Namespace) -> None:
    folder = new_session(practice_dir())
    try:
        record.record(folder / "audio.wav")
    except BaseException:
        if not (folder / "audio.wav").exists():
            folder.rmdir()
        raise
    finish(folder, args.topic)


def cmd_process(args: argparse.Namespace) -> None:
    if not args.file.is_file():
        raise SystemExit(f"No such file: {args.file}")
    folder = new_session(practice_dir())
    code = subprocess.run(
        ["ffmpeg", "-nostdin", "-loglevel", "error", "-i", str(args.file.resolve()),
         "-ar", "16000", "-ac", "1", "-c:a", "pcm_s16le", str(folder / "audio.wav")]
    ).returncode
    if code != 0:
        shutil.rmtree(folder)  # created just above; holds only the failed conversion
        raise SystemExit(f"ffmpeg could not read {args.file}")
    finish(folder, args.topic)


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(prog="practice", description=__doc__)
    commands = parser.add_subparsers(required=True)
    p = commands.add_parser("record", help="record until Enter, then process")
    p.set_defaults(run=cmd_record)
    q = commands.add_parser("process", help="process any audio file")
    q.add_argument("file", type=Path)
    q.set_defaults(run=cmd_process)
    for sub in (p, q):
        sub.add_argument("--topic", default="")
    args = parser.parse_args(argv)
    args.run(args)


if __name__ == "__main__":
    main()
