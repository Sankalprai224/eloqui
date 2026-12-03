import json
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "server"))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import sync  # noqa: E402
from test_server import fake_store, run  # noqa: E402


def git(folder, *args):
    return subprocess.run(["git", "-C", str(folder), *args], capture_output=True, text=True, check=True).stdout


def make(tmp_path, notes=lambda track: "notes" if track == "english" else None, public=lambda repo: False):
    remote = tmp_path / "remote.git"
    subprocess.run(["git", "init", "-q", "--bare", "-b", "main", str(remote)], check=True)
    store = fake_store(tmp_path / "data")
    backup = sync.Sync(store.db, tmp_path / "clone", str(remote), notes, public)
    return remote, store, backup


def test_backup_holds_both_folders_and_keeps_the_users_own_files(tmp_path):
    remote, store, backup = make(tmp_path)
    run(store, "recording-s1")
    backup.run_once()
    assert backup.status["error"] is None
    names = git(remote, "ls-tree", "-r", "--name-only", "main").split()
    assert {"english/STATE.md", "english/mistakes.jsonl", "interview/mistakes.jsonl"} <= set(names)
    assert not any(n.endswith((".wav", ".db")) for n in names)
    assert json.loads(git(remote, "show", "main:english/mistakes.jsonl"))["quote"] == "I go"

    other = tmp_path / "other"
    subprocess.run(["git", "clone", "-q", str(remote), str(other)], check=True)
    (other / "README.md").write_text("mine")
    git(other, "add", "-A")
    git(other, "-c", "user.name=u", "-c", "user.email=u@x", "commit", "-qm", "mine")
    git(other, "push", "-q")
    backup.notes = lambda track: None
    store.db.set_status(store.db.mistakes("english")[0]["id"], "dismissed")
    backup.run_once()
    assert git(remote, "show", "main:README.md") == "mine"
    assert git(remote, "show", "main:english/STATE.md") == "notes"
    assert "dismissed" in git(remote, "show", "main:english/mistakes.jsonl")
    count = git(remote, "rev-list", "--count", "main")
    backup.run_once()
    assert git(remote, "rev-list", "--count", "main") == count


def test_nothing_goes_to_a_public_repository_and_secrets_are_left_out(tmp_path):
    remote, store, backup = make(tmp_path, public=lambda repo: True)
    backup.run_once()
    assert "public" in backup.status["error"]
    assert git(remote, "for-each-ref") == ""
    files = sync.export(store.db, lambda track: "token sk-ant-abcdefghijklmnop")
    assert not any(p.endswith("STATE.md") for p in files)


def test_each_track_is_committed_to_its_own_folder(tmp_path):
    remote, store, backup = make(tmp_path)
    run(store, "recording-e1")
    backup.run_once()
    run(store, "recording-i1", "interview")
    backup.run_once()
    last = git(remote, "log", "-1", "--name-only", "--format=%s").split("\n")
    assert last[0].startswith("interview progress")
    assert all(name.startswith("interview/") for name in last[1:] if name)
