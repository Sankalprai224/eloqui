"""SQLite store for sessions and categorised mistakes: the source of all numbers."""

import sqlite3
from contextlib import contextmanager
from pathlib import Path

TRACKS = ("english", "interview")
CATEGORIES = (
    "tense", "agreement", "article", "preposition", "plural/countable",
    "verb pattern", "word order", "word choice", "other",
)
STATUSES = ("open", "dismissed")
WINDOW = 5  # sessions in each half of a trend; fewer than two windows shows none

SCHEMA = """
CREATE TABLE IF NOT EXISTS sessions (
    id TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    track TEXT NOT NULL,
    created TEXT NOT NULL,
    transcript TEXT NOT NULL,
    duration REAL NOT NULL,
    words INTEGER NOT NULL,
    wpm REAL NOT NULL,
    speaking_wpm REAL NOT NULL,
    fillers INTEGER NOT NULL,
    long_pauses INTEGER NOT NULL
);
CREATE TABLE IF NOT EXISTS mistakes (
    id INTEGER PRIMARY KEY,
    session TEXT NOT NULL REFERENCES sessions(id),
    quote TEXT NOT NULL,
    correction TEXT NOT NULL,
    reason TEXT NOT NULL,
    category TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'open'
);
CREATE TABLE IF NOT EXISTS chats (
    id INTEGER PRIMARY KEY,
    track TEXT NOT NULL,
    session TEXT,
    active REAL NOT NULL,
    closed INTEGER NOT NULL DEFAULT 0,
    dirty INTEGER NOT NULL DEFAULT 0  -- has messages the saved notes do not cover
);
CREATE TABLE IF NOT EXISTS messages (
    id INTEGER PRIMARY KEY,
    chat INTEGER NOT NULL REFERENCES chats(id),
    role TEXT NOT NULL,
    text TEXT NOT NULL,
    state TEXT NOT NULL,
    error TEXT,
    created TEXT NOT NULL
);
"""

SESSION_FIELDS = (
    "id", "name", "track", "created", "transcript", "duration", "words", "wpm",
    "speaking_wpm", "fillers", "long_pauses",
)


class Database:
    def __init__(self, path: Path):
        self.path = path
        with self.connect() as db:
            db.executescript(SCHEMA)
            if "dirty" not in [c["name"] for c in db.execute("PRAGMA table_info(chats)")]:
                db.execute("ALTER TABLE chats ADD COLUMN dirty INTEGER NOT NULL DEFAULT 0")
                db.execute("UPDATE chats SET dirty = 1 WHERE closed = 0")

    @contextmanager
    def connect(self):
        """One short-lived connection per operation, so any thread may call."""
        db = sqlite3.connect(self.path, timeout=30)
        db.row_factory = sqlite3.Row
        db.execute("PRAGMA foreign_keys = ON")
        try:
            with db:  # commits, or rolls back on an exception
                yield db
        finally:
            db.close()

    def save(self, session: dict, mistakes: list[dict]) -> None:
        """Store a checked session and its mistakes together, or neither."""
        with self.connect() as db:
            db.execute(
                f"INSERT INTO sessions ({', '.join(SESSION_FIELDS)}) "
                f"VALUES ({', '.join(':' + f for f in SESSION_FIELDS)})",
                session,
            )
            db.executemany(
                "INSERT INTO mistakes (session, quote, correction, reason, category) "
                "VALUES (:session, :quote, :correction, :reason, :category)",
                [{**m, "session": session["id"]} for m in mistakes],
            )

    def has(self, session_id: str) -> bool:
        with self.connect() as db:
            return db.execute("SELECT 1 FROM sessions WHERE id = ?", (session_id,)).fetchone() is not None

    def session_mistakes(self, session_id: str) -> list[dict]:
        with self.connect() as db:
            rows = db.execute("SELECT * FROM mistakes WHERE session = ? ORDER BY id", (session_id,))
            return [dict(r) for r in rows]

    def mistakes(self, track: str) -> list[dict]:
        """Every mistake of a track, dismissed ones included, newest first."""
        with self.connect() as db:
            rows = db.execute(
                "SELECT m.*, s.created, s.name AS session_name FROM mistakes m "
                "JOIN sessions s ON s.id = m.session WHERE s.track = ? "
                "ORDER BY s.created DESC, m.id DESC",
                (track,),
            )
            return [dict(r) for r in rows]

    def recordings(self, track: str, limit: int = 100) -> list[dict]:
        """Checked recordings with their mistakes, newest first."""
        with self.connect() as db:
            sessions = [dict(r) for r in db.execute(
                "SELECT id, created, duration, words, wpm, fillers, long_pauses, transcript "
                "FROM sessions WHERE track = ? ORDER BY created DESC, rowid DESC LIMIT ?",
                (track, limit),
            )]
        for s in sessions:
            s["mistakes"] = self.session_mistakes(s["id"])
        return sessions

    def set_status(self, mistake_id: int, status: str) -> bool:
        with self.connect() as db:
            done = db.execute("UPDATE mistakes SET status = ? WHERE id = ?", (status, mistake_id))
            return done.rowcount == 1

    def dashboard(self, track: str) -> dict:
        with self.connect() as db:
            sessions = [dict(r) for r in db.execute(
                "SELECT s.id, s.name, s.created, s.duration, s.words, s.wpm, s.speaking_wpm, "
                "s.fillers, s.long_pauses, COUNT(m.id) AS mistakes FROM sessions s "
                "LEFT JOIN mistakes m ON m.session = s.id AND m.status = 'open' "
                "WHERE s.track = ? GROUP BY s.id ORDER BY s.created, s.rowid",
                (track,),
            )]
        found = [m for m in self.mistakes(track) if m["status"] == "open"]
        words = sum(s["words"] for s in sessions)
        recent = sessions[-WINDOW:]
        before = sessions[-2 * WINDOW:-WINDOW] if len(sessions) >= 2 * WINDOW else []

        def rate(category: str, group: list[dict]) -> float | None:
            total = sum(s["words"] for s in group)
            if not total:
                return None
            ids = {s["id"] for s in group}
            count = sum(m["category"] == category and m["session"] in ids for m in found)
            return round(count * 100 / total, 2)

        weak = []
        for category in CATEGORIES:
            count = sum(m["category"] == category for m in found)
            if count:
                weak.append({
                    "category": category,
                    "count": count,
                    "per_100_words": round(count * 100 / words, 2) if words else 0.0,
                    "recent": rate(category, recent) if before else None,
                    "before": rate(category, before) if before else None,
                })
        weak.sort(key=lambda w: -w["count"])
        return {
            "sessions": sessions,
            "weak_areas": weak,
            "words": words,
            "sessions_needed_for_trend": max(2 * WINDOW - len(sessions), 0),
        }
