"""Check that every quote in a session's summary.md appears in its transcript.txt.

A quote is a line starting with "> ". It must match the transcript exactly,
apart from spacing, without cutting a word or dropping its (?) mark.
"""

import argparse
import json
import re
from pathlib import Path

from transcriber import cli, metrics


def quotes(summary: str) -> list[str]:
    return [line[1:].strip() for line in summary.splitlines() if line.startswith(">")]


def squash(text: str) -> str:
    return " ".join(text.split())


def found(quote: str, body: str) -> bool:
    quote = squash(quote)
    if not quote:
        return False
    start = r"(?<![\w'])" if re.match(r"\w", quote) else ""
    end = r"(?![\w']|[^\w\s(\[]*\(\?\))" if re.search(r"\w\W?$", quote) else ""
    return re.search(start + re.escape(quote) + end, body) is not None


def check(folder: Path) -> tuple[int, list[str]]:
    """Return the number of quotes and those missing from the transcript."""
    text = (folder / "transcript.txt").read_text()
    body = squash(text.partition("\n")[2])  # the first line is the header, not speech
    all_quotes = quotes((folder / "summary.md").read_text())
    return len(all_quotes), [q for q in all_quotes if not found(q, body)]


def pending(practice: Path) -> list[Path]:
    """Sessions with speech that have no summary, or one with bad quotes."""
    out = []
    for folder in sorted((practice / "sessions").glob("*"), key=metrics.session_order):
        words_file = folder / "words.json"
        if not words_file.exists() or not (folder / "transcript.txt").exists():
            continue
        if not metrics.compute(json.loads(words_file.read_text())["words"])["words"]:
            continue
        if not (folder / "summary.md").exists() or check(folder)[1]:
            out.append(folder)
    return out


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path, nargs="?", help="session folder to check")
    parser.add_argument("--pending", action="store_true", help="list unreviewed sessions")
    args = parser.parse_args(argv)

    if args.pending:
        for folder in pending(cli.practice_dir()):
            print(folder)
        return
    if not args.folder:
        parser.error("give a session folder or --pending")
    for name in ("transcript.txt", "summary.md"):
        if not (args.folder / name).is_file():
            raise SystemExit(f"Missing {args.folder / name}")
    count, missing = check(args.folder)
    for quote in missing:
        print(f"Not in transcript: {quote}")
    print(f"{count} quotes checked, {len(missing)} not found")
    if missing:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
