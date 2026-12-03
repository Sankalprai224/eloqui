"""Chats with Claude about the prep. Claude runs as the user `prep`, which has no
sudo; it can read and edit only its prep folder. One reply is produced at a time.
"""

import datetime
import json
import queue
import re
import subprocess
import threading
import time

import prep_db

MAX_TEXT = 8000
IDLE_SECONDS = 55 * 60
RUNNER = ["sudo", "-n", "-u", "prep", "/opt/claude/chat.sh"]
FOLDER = "/home/prep/prep"

ROLES = {
    "english": "You are the user's spoken-English coach.",
    "interview": (
        "You are the user's mock interviewer and interview coach. If your notes do not "
        "say what role and kind of interview they are preparing for, ask first. Ask one "
        "question at a time; after each answer give short, honest feedback on content and "
        "wording, then ask the next question."
    ),
}

SYSTEM = """{role} Reply in short, plain text suited to a phone screen: no tables,
little formatting.
At the start of a chat, read {track}/PROGRESS.md (numbers, written by the server;
do not edit it) and {track}/STATE.md (your notes) if they exist.
Do not read other files unless the user asks about a past session."""

AFTER_CHECK = {
    "english": "Respond to what I said, then briefly help me with the mistakes.",
    "interview": ("Treat my message as my answer in the mock interview: give feedback on it, "
                  "mention the language mistakes briefly, then ask the next question."),
}


def system_prompt(track: str) -> str:
    return SYSTEM.format(role=ROLES[track], track=track)

SAVE = """The chat is over. Rewrite {track}/STATE.md for your next chat: the
user's level, top weak areas, anything being practised, and the next step. Keep
it under 40 lines, replacing old notes rather than adding to them. Reply "saved"."""


def title(text: str) -> str:
    """A chat's name in the history: its first words, without pause and filler marks."""
    return " ".join(re.sub(r"\[[^\]]*\]|\(\?\)", "", text).split())[:90]


def now() -> str:
    return datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds")


def run_claude(prompt: str, session: str | None, track: str, on_text) -> str:
    """Stream one reply, calling on_text with everything so far. Returns the
    Claude session id, which continues this chat next time."""
    command = [*RUNNER, "--append-system-prompt", system_prompt(track)]
    if session:
        command += ["--resume", session]
    process = subprocess.Popen(
        command, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True
    )
    process.stdin.write(prompt)
    process.stdin.close()
    text, noise, result = "", [], None
    for line in process.stdout:
        try:
            event = json.loads(line)
        except ValueError:
            noise.append(line)
            continue
        if event.get("type") == "stream_event":
            inner = event["event"]
            if inner.get("type") == "content_block_start" and text and inner["content_block"]["type"] == "text":
                text += "\n\n"
            elif inner.get("type") == "content_block_delta" and inner["delta"].get("type") == "text_delta":
                text += inner["delta"]["text"]
                on_text(text)
        elif event.get("type") == "result":
            result = event
    process.wait()
    if result is None or result.get("is_error"):
        detail = (result or {}).get("result") or "".join(noise)
        raise RuntimeError(f"claude failed ({process.returncode}): {str(detail)[-500:]}")
    on_text(text or str(result.get("result", "")))
    return result["session_id"]


def write_progress(track: str, text: str) -> None:
    subprocess.run(
        ["sudo", "-n", "-u", "prep", "sh", "-c",
         f"mkdir -p {FOLDER}/{track} && cat > {FOLDER}/{track}/PROGRESS.md"],
        input=text, text=True, check=True, timeout=30,
    )


def progress_text(db: prep_db.Database, track: str) -> str:
    board = db.dashboard(track)
    lines = [f"# {track} progress (numbers from the server)",
             f"recordings: {len(board['sessions'])} | words spoken: {board['words']}", "", "## Weak areas"]
    lines += [f"- {a['category']}: {a['count']} ({a['per_100_words']} per 100 words)"
              for a in board["weak_areas"]] or ["- none yet"]
    lines += ["", "## Latest mistakes"]
    lines += [f"- \"{m['quote']}\" -> \"{m['correction']}\" ({m['category']})"
              for m in db.mistakes(track) if m["status"] == "open"][:15] or ["- none yet"]
    return "\n".join(lines) + "\n"


class Chats:
    def __init__(self, store, runner=run_claude, progress=write_progress):
        self.store = store
        self.db = store.db
        self.runner = runner
        self.progress = progress
        self.jobs: queue.Queue = queue.Queue()
        self.lock = threading.RLock()
        with self.db.connect() as db:  # a restart cut these off
            db.execute("UPDATE messages SET state = 'failed', error = 'interrupted by a restart' "
                       "WHERE state = 'pending'")

    def view(self, track: str) -> dict:
        with self.db.connect() as db:
            chat = db.execute("SELECT id FROM chats WHERE track = ? AND closed = 0", (track,)).fetchone()
        number = chat["id"] if chat else None
        return {"chat": number, "messages": self.messages(number)}

    def messages(self, number: int | None) -> list[dict]:
        with self.db.connect() as db:
            rows = db.execute(
                "SELECT id, role, text, state, error FROM messages WHERE chat = ? ORDER BY id", (number,)
            )
            return [dict(r) for r in rows]

    def history(self, track: str, limit: int = 100) -> list[dict]:
        """Every chat with something in it, most recently used first."""
        with self.db.connect() as db:
            rows = db.execute(
                "SELECT c.id, c.active, c.closed = 0 AS open, COUNT(m.id) AS messages, "
                "(SELECT text FROM messages f WHERE f.chat = c.id AND f.role = 'user' ORDER BY f.id LIMIT 1) AS title "
                "FROM chats c JOIN messages m ON m.chat = c.id WHERE c.track = ? "
                "GROUP BY c.id ORDER BY c.active DESC LIMIT ?", (track, limit),
            )
            return [{"id": r["id"], "title": title(r["title"] or ""), "messages": r["messages"],
                     "open": bool(r["open"]),
                     "updated": datetime.datetime.fromtimestamp(r["active"], datetime.timezone.utc).isoformat()}
                    for r in rows]

    def reopen(self, track: str, number: int) -> tuple[int, dict]:
        """Make an earlier chat the current one, ending the one that was open."""
        with self.lock:
            with self.db.connect() as db:
                wanted = db.execute("SELECT closed FROM chats WHERE id = ? AND track = ?", (number, track)).fetchone()
                busy = db.execute(
                    "SELECT 1 FROM messages m JOIN chats c ON c.id = m.chat "
                    "WHERE c.track = ? AND c.closed = 0 AND m.state = 'pending'", (track,)).fetchone()
            if wanted is None:
                return 404, {"error": "no such chat"}
            if wanted["closed"]:
                if busy:
                    return 409, {"error": "wait for the current reply first"}
                self.close(track)
                with self.db.connect() as db:
                    db.execute("UPDATE chats SET closed = 0, active = ? WHERE id = ?", (time.time(), number))
            return 200, {"chat": number}

    def send(self, track: str, text: str, recording: str | None = None) -> tuple[int, dict]:
        """Queue a message. With a recording, its original transcript is checked
        first; `text` is only what Claude is told."""
        with self.lock:
            if recording and not self.store.claim(recording, track):
                return 409, {"error": "that recording is not waiting to be sent"}
            with self.db.connect() as db:
                chat = db.execute("SELECT id FROM chats WHERE track = ? AND closed = 0", (track,)).fetchone()
                number = chat["id"] if chat else db.execute(
                    "INSERT INTO chats (track, active) VALUES (?, ?)", (track, time.time())
                ).lastrowid
                db.execute("UPDATE chats SET active = ?, dirty = 1 WHERE id = ?", (time.time(), number))
                db.execute("INSERT INTO messages (chat, role, text, state, created) "
                           "VALUES (?, 'user', ?, 'done', ?)", (number, text, now()))
                reply = db.execute("INSERT INTO messages (chat, role, text, state, created) "
                                   "VALUES (?, 'assistant', '', 'pending', ?)", (number, now())).lastrowid
        self.jobs.put(("reply", number, reply, text, recording))
        return 202, {"chat": number, "reply": reply}

    def close(self, track: str) -> None:
        with self.lock, self.db.connect() as db:
            for row in db.execute("SELECT id, dirty FROM chats WHERE track = ? AND closed = 0", (track,)).fetchall():
                db.execute("UPDATE chats SET closed = 1, dirty = 0 WHERE id = ?", (row["id"],))
                if row["dirty"]:
                    self.jobs.put(("save", row["id"]))

    def close_idle(self, at: float | None = None) -> None:
        limit = (at or time.time()) - IDLE_SECONDS
        with self.db.connect() as db:
            idle = db.execute(
                "SELECT track FROM chats c WHERE closed = 0 AND active < ? AND NOT EXISTS "
                "(SELECT 1 FROM messages m WHERE m.chat = c.id AND m.state = 'pending')", (limit,)
            ).fetchall()
        for row in idle:
            self.close(row["track"])

    def update(self, message: int, **fields) -> None:
        with self.db.connect() as db:
            db.execute(f"UPDATE messages SET {', '.join(f + ' = :' + f for f in fields)} WHERE id = :id",
                       {**fields, "id": message})

    def chat(self, number: int) -> dict:
        with self.db.connect() as db:
            return dict(db.execute("SELECT * FROM chats WHERE id = ?", (number,)).fetchone())

    def reply(self, number: int, message: int, text: str, recording: str | None) -> None:
        try:
            chat = self.chat(number)
            prompt = text
            if recording:
                review = self.store.check(recording)
                prompt = (f"I just practised speaking. My message:\n{text}\n\n"
                          f"The server checked the recording and saved these mistakes:\n{review}\n\n"
                          f"{AFTER_CHECK[chat['track']]}")
            if not chat["session"]:
                self.progress(chat["track"], progress_text(self.db, chat["track"]))
            shown = [0.0]

            def show(so_far: str) -> None:
                if time.monotonic() - shown[0] > 0.4:
                    shown[0] = time.monotonic()
                    self.update(message, text=so_far)

            final = [""]

            def on_text(so_far: str) -> None:
                final[0] = so_far
                show(so_far)

            try:
                session = self.runner(prompt, chat["session"], chat["track"], on_text)
            except RuntimeError as error:
                if not chat["session"] or "No conversation found" not in str(error):
                    raise
                # Claude no longer holds this old chat: start over, telling it what was said.
                earlier = "\n".join(f"{m['role']}: {m['text']}" for m in self.messages(number)[-22:-2])
                session = self.runner(f"Our chat so far:\n{earlier}\n\nNow:\n{prompt}",
                                      None, chat["track"], on_text)
            with self.db.connect() as db:
                db.execute("UPDATE chats SET session = ?, active = ? WHERE id = ?",
                           (session, time.time(), number))
            self.update(message, text=final[0], state="done")
        except (Exception, SystemExit) as error:
            print(f"chat {number}: {error}", flush=True)
            self.update(message, state="failed", error=str(error)[-300:])

    def save(self, number: int) -> None:
        chat = self.chat(number)
        if not chat["session"]:
            return
        try:
            self.progress(chat["track"], progress_text(self.db, chat["track"]))
            self.runner(SAVE.format(track=chat["track"]), chat["session"], chat["track"], lambda text: None)
            self.store.changed()
        except Exception as error:
            print(f"chat {number}: notes not saved: {error}", flush=True)

    def run_one(self) -> None:
        kind, *args = self.jobs.get()
        getattr(self, kind)(*args)

    def work(self) -> None:
        while True:
            self.run_one()

    def watch(self) -> None:
        while True:
            time.sleep(60)
            self.close_idle()
