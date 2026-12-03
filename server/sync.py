"""Back up progress as text files to the user's private GitHub repository.

The server's database stays the source: english/ and interview/ in the repository
are rewritten from it. The deploy key belongs to the server's own user; the chat
agent (`prep`) cannot read it and never writes into the clone. No audio is sent.
"""

import datetime
import json
import os
import re
import shutil
import subprocess
import threading
import time
import urllib.error
import urllib.request
from pathlib import Path

import chat
import prep_db

SECRET = re.compile(r"sk-ant-[A-Za-z0-9_-]{10,}|gh[pousr]_[A-Za-z0-9]{20,}|PRIVATE KEY")
MAX_NOTES = 20_000
QUIET = 30  # seconds to wait after a change, so one push covers several
RETRY = 3600


def read_notes(track: str) -> str | None:
    """STATE.md as written by the agent, read with the agent's own rights."""
    done = subprocess.run(
        ["sudo", "-n", "-u", "prep", "sh", "-c",
         f'f={chat.FOLDER}/{track}/STATE.md; [ -f "$f" ] && [ ! -L "$f" ] && head -c {MAX_NOTES} "$f"'],
        capture_output=True, text=True, errors="replace", timeout=30,
    )
    return done.stdout if done.returncode == 0 else None


def is_public(repo: str) -> bool:
    """Without signing in, GitHub shows a repository only if it is public."""
    name = repo.removeprefix("git@github.com:").removesuffix(".git")
    try:
        urllib.request.urlopen(f"https://api.github.com/repos/{name}", timeout=20).close()
        return True
    except urllib.error.HTTPError as error:
        if error.code == 404:
            return False
        raise


def export(db: prep_db.Database, notes=read_notes) -> dict[str, str]:
    """Every file to be kept, by its path in the repository."""
    files = {}
    for track in prep_db.TRACKS:
        mistakes = db.mistakes(track)[::-1]  # oldest first, so new lines are appended
        with db.connect() as connection:
            sessions = [dict(r) for r in connection.execute(
                "SELECT * FROM sessions WHERE track = ? ORDER BY created, rowid", (track,))]
        files[f"{track}/mistakes.jsonl"] = "".join(
            json.dumps({k: m[k] for k in ("session", "created", "quote", "correction", "reason",
                                          "category", "status")}) + "\n" for m in mistakes)
        files[f"{track}/sessions.jsonl"] = "".join(
            json.dumps({k: v for k, v in s.items() if k != "transcript"}) + "\n" for s in sessions)
        for s in sessions:
            found = [f'- "{m["quote"]}" -> "{m["correction"]}" ({m["category"]}: {m["reason"]})'
                     + (" [dismissed]" if m["status"] == "dismissed" else "")
                     for m in mistakes if m["session"] == s["id"]]
            files[f"{track}/sessions/{s['created'][:10]}-{s['id'][:8]}.md"] = (
                f"# {s['created']}\n\n{s['words']} words, {s['duration']:.0f} s, {s['wpm']:.0f} wpm, "
                f"{s['fillers']} fillers, {s['long_pauses']} long pauses\n\n## Said\n\n{s['transcript']}\n\n"
                "## Mistakes\n\n" + ("\n".join(found) or "- none") + "\n")
        state = notes(track)
        if state:
            files[f"{track}/STATE.md"] = state
    for path in [p for p, text in files.items() if SECRET.search(text)]:
        print(f"sync: left out {path}: it looks like it holds a secret", flush=True)
        del files[path]
    return files


class Sync:
    def __init__(self, db, clone: Path, repo: str | None, notes=read_notes, public=is_public):
        self.db, self.clone, self.repo = db, clone, repo
        self.notes, self.public = notes, public
        self.wanted = threading.Event()
        self.status = {"configured": bool(repo), "pushed": None, "error": None}

    def request(self) -> None:
        self.wanted.set()

    def git(self, *args: str) -> str:
        done = subprocess.run(
            ["git", "-C", str(self.clone), "-c", "core.hooksPath=/dev/null",
             "-c", "user.name=Prep server", "-c", "user.email=prep@localhost", *args],
            capture_output=True, text=True, timeout=120,
        )
        if done.returncode != 0:
            raise RuntimeError(f"git {args[0]}: {done.stderr.strip()[-300:]}")
        return done.stdout

    def push(self) -> None:
        if self.public(self.repo):
            raise RuntimeError("the repository is public; make it private first")
        if not (self.clone / ".git").is_dir():
            self.clone.mkdir(parents=True, exist_ok=True)
            self.git("init", "-q", "-b", "main")
            self.git("remote", "add", "origin", self.repo)
        self.git("remote", "set-url", "origin", self.repo)
        self.git("fetch", "-q", "origin")
        if self.git("ls-remote", "--heads", "origin", "main").strip():
            self.git("reset", "-q", "--hard", "origin/main")
            self.git("clean", "-q", "-fd")
        kept = {}  # notes already in the repository stay if there are none to replace them
        for track in prep_db.TRACKS:
            old = self.clone / track / "STATE.md"
            if old.is_file() and not old.is_symlink():
                kept[f"{track}/STATE.md"] = old.read_text(errors="replace")
            target = self.clone / track
            if target.is_symlink() or target.is_file():
                target.unlink()
            elif target.is_dir():
                shutil.rmtree(target)
        for path, text in {**kept, **export(self.db, self.notes)}.items():
            file = self.clone / path
            file.parent.mkdir(parents=True, exist_ok=True)
            file.write_text(text)
        for track in prep_db.TRACKS:  # one commit per track that changed
            self.git("add", "-A", "--", track)
            if self.git("status", "--porcelain", "--", track).strip():
                self.git("commit", "-q", "-m", f"{track} progress {chat.now()}", "--", track)
        if self.git("rev-list", "-n", "1", "--all").strip():
            self.git("push", "-q", "origin", "HEAD:main")

    def run_once(self) -> None:
        try:
            self.push()
            self.status.update(pushed=chat.now(), error=None)
        except Exception as error:
            print(f"sync: {error}", flush=True)
            self.status["error"] = str(error)[-300:]

    def work(self) -> None:
        while True:
            self.wanted.wait(RETRY)
            time.sleep(QUIET)
            self.wanted.clear()
            self.run_once()
