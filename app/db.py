"""Ma'lumotlar qatlami (Repository): SQLite bilan ishlash.

Qoida: SQL so'rovlarda faqat parametrlar (?) ishlatiladi —
satrlarni qo'shib so'rov yasash taqiqlangan (SQL-injection himoyasi).
"""
import json
import sqlite3
import threading
from pathlib import Path

from .models import Group, Notification, Submission, Task, User

SCHEMA = """
CREATE TABLE IF NOT EXISTS users (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    username      TEXT NOT NULL UNIQUE,
    full_name     TEXT NOT NULL,
    role          TEXT NOT NULL CHECK (role IN ('coach','student','parent')),
    password_hash TEXT NOT NULL,
    parent_code   TEXT NOT NULL DEFAULT '',
    created_at    TEXT NOT NULL DEFAULT (datetime('now'))
);
CREATE TABLE IF NOT EXISTS groups_ (
    id        INTEGER PRIMARY KEY AUTOINCREMENT,
    name      TEXT NOT NULL,
    coach_id  INTEGER NOT NULL REFERENCES users(id),
    join_code TEXT NOT NULL UNIQUE
);
CREATE TABLE IF NOT EXISTS memberships (
    group_id   INTEGER NOT NULL REFERENCES groups_(id),
    student_id INTEGER NOT NULL REFERENCES users(id),
    PRIMARY KEY (group_id, student_id)
);
CREATE TABLE IF NOT EXISTS parent_links (
    parent_id  INTEGER NOT NULL REFERENCES users(id),
    student_id INTEGER NOT NULL REFERENCES users(id),
    PRIMARY KEY (parent_id, student_id)
);
CREATE TABLE IF NOT EXISTS tasks (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    group_id   INTEGER NOT NULL REFERENCES groups_(id),
    title      TEXT NOT NULL,
    fen        TEXT NOT NULL,
    answers    TEXT NOT NULL,
    difficulty INTEGER NOT NULL,
    deadline   TEXT NOT NULL,
    created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS submissions (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    task_id    INTEGER NOT NULL REFERENCES tasks(id),
    student_id INTEGER NOT NULL REFERENCES users(id),
    move       TEXT NOT NULL,
    is_correct INTEGER NOT NULL,
    attempt    INTEGER NOT NULL,
    score      INTEGER NOT NULL,
    created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS notifications (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id    INTEGER NOT NULL REFERENCES users(id),
    text       TEXT NOT NULL,
    is_read    INTEGER NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL DEFAULT (datetime('now'))
);
CREATE TABLE IF NOT EXISTS attendance (
    group_id   INTEGER NOT NULL REFERENCES groups_(id),
    student_id INTEGER NOT NULL REFERENCES users(id),
    day        TEXT NOT NULL,
    present    INTEGER NOT NULL,
    PRIMARY KEY (group_id, student_id, day)
);
"""


class Database:
    """SQLite ulanishini va yozish qulfini (lock) saqlaydi."""

    def __init__(self, path: str):
        if path != ":memory:":
            Path(path).parent.mkdir(parents=True, exist_ok=True)
        self.conn = sqlite3.connect(path, check_same_thread=False)
        self.conn.row_factory = sqlite3.Row
        self.conn.execute("PRAGMA foreign_keys = ON")
        self.lock = threading.Lock()
        self.conn.executescript(SCHEMA)

    def close(self) -> None:
        self.conn.close()

    def __del__(self):
        try:
            self.conn.close()
        except Exception:
            pass

    def execute(self, sql: str, params: tuple = ()) -> sqlite3.Cursor:
        with self.lock:
            cur = self.conn.execute(sql, params)
            self.conn.commit()
            return cur

    def query(self, sql: str, params: tuple = ()) -> list:
        with self.lock:
            return self.conn.execute(sql, params).fetchall()

    def query_one(self, sql: str, params: tuple = ()):
        rows = self.query(sql, params)
        return rows[0] if rows else None


def _user(row) -> User:
    return User(row["id"], row["username"], row["full_name"], row["role"],
                row["password_hash"], row["parent_code"])


def _task(row) -> Task:
    return Task(row["id"], row["group_id"], row["title"], row["fen"],
                json.loads(row["answers"]), row["difficulty"],
                row["deadline"], row["created_at"])


class UserRepository:
    def __init__(self, db: Database):
        self.db = db

    def add(self, username, full_name, role, password_hash, parent_code="") -> User:
        cur = self.db.execute(
            "INSERT INTO users (username, full_name, role, password_hash, parent_code)"
            " VALUES (?, ?, ?, ?, ?)",
            (username, full_name, role, password_hash, parent_code))
        return self.by_id(cur.lastrowid)

    def by_id(self, user_id: int):
        row = self.db.query_one("SELECT * FROM users WHERE id = ?", (user_id,))
        return _user(row) if row else None

    def by_username(self, username: str):
        row = self.db.query_one("SELECT * FROM users WHERE username = ?", (username,))
        return _user(row) if row else None

    def by_parent_code(self, code: str):
        row = self.db.query_one(
            "SELECT * FROM users WHERE parent_code = ? AND role = 'student'", (code,))
        return _user(row) if row else None


class GroupRepository:
    def __init__(self, db: Database):
        self.db = db

    @staticmethod
    def _group(row) -> Group:
        return Group(row["id"], row["name"], row["coach_id"], row["join_code"])

    def add(self, name, coach_id, join_code) -> Group:
        cur = self.db.execute(
            "INSERT INTO groups_ (name, coach_id, join_code) VALUES (?, ?, ?)",
            (name, coach_id, join_code))
        return self.by_id(cur.lastrowid)

    def by_id(self, group_id):
        row = self.db.query_one("SELECT * FROM groups_ WHERE id = ?", (group_id,))
        return self._group(row) if row else None

    def by_code(self, code):
        row = self.db.query_one("SELECT * FROM groups_ WHERE join_code = ?", (code,))
        return self._group(row) if row else None

    def by_coach(self, coach_id):
        rows = self.db.query("SELECT * FROM groups_ WHERE coach_id = ? ORDER BY id", (coach_id,))
        return [self._group(r) for r in rows]

    def by_student(self, student_id):
        rows = self.db.query(
            "SELECT g.* FROM groups_ g JOIN memberships m ON m.group_id = g.id"
            " WHERE m.student_id = ? ORDER BY g.id", (student_id,))
        return [self._group(r) for r in rows]

    def add_member(self, group_id, student_id):
        self.db.execute(
            "INSERT OR IGNORE INTO memberships (group_id, student_id) VALUES (?, ?)",
            (group_id, student_id))

    def is_member(self, group_id, student_id) -> bool:
        return self.db.query_one(
            "SELECT 1 FROM memberships WHERE group_id = ? AND student_id = ?",
            (group_id, student_id)) is not None

    def members(self, group_id) -> list:
        rows = self.db.query(
            "SELECT u.* FROM users u JOIN memberships m ON m.student_id = u.id"
            " WHERE m.group_id = ? ORDER BY u.full_name", (group_id,))
        return [_user(r) for r in rows]


class ParentLinkRepository:
    def __init__(self, db: Database):
        self.db = db

    def add(self, parent_id, student_id):
        self.db.execute(
            "INSERT OR IGNORE INTO parent_links (parent_id, student_id) VALUES (?, ?)",
            (parent_id, student_id))

    def children(self, parent_id) -> list:
        rows = self.db.query(
            "SELECT u.* FROM users u JOIN parent_links p ON p.student_id = u.id"
            " WHERE p.parent_id = ? ORDER BY u.full_name", (parent_id,))
        return [_user(r) for r in rows]

    def parents_of(self, student_id) -> list:
        rows = self.db.query(
            "SELECT parent_id FROM parent_links WHERE student_id = ?", (student_id,))
        return [r["parent_id"] for r in rows]


class TaskRepository:
    def __init__(self, db: Database):
        self.db = db

    def add(self, group_id, title, fen, answers, difficulty, deadline, created_at) -> Task:
        cur = self.db.execute(
            "INSERT INTO tasks (group_id, title, fen, answers, difficulty, deadline, created_at)"
            " VALUES (?, ?, ?, ?, ?, ?, ?)",
            (group_id, title, fen, json.dumps(answers), difficulty, deadline, created_at))
        return self.by_id(cur.lastrowid)

    def by_id(self, task_id):
        row = self.db.query_one("SELECT * FROM tasks WHERE id = ?", (task_id,))
        return _task(row) if row else None

    def by_group(self, group_id) -> list:
        rows = self.db.query(
            "SELECT * FROM tasks WHERE group_id = ? ORDER BY deadline DESC, id DESC", (group_id,))
        return [_task(r) for r in rows]


class SubmissionRepository:
    def __init__(self, db: Database):
        self.db = db

    @staticmethod
    def _sub(row) -> Submission:
        return Submission(row["id"], row["task_id"], row["student_id"], row["move"],
                          bool(row["is_correct"]), row["attempt"], row["score"],
                          row["created_at"])

    def add(self, task_id, student_id, move, is_correct, attempt, score, created_at):
        cur = self.db.execute(
            "INSERT INTO submissions (task_id, student_id, move, is_correct, attempt,"
            " score, created_at) VALUES (?, ?, ?, ?, ?, ?, ?)",
            (task_id, student_id, move, int(is_correct), attempt, score, created_at))
        return cur.lastrowid

    def for_task_student(self, task_id, student_id) -> list:
        rows = self.db.query(
            "SELECT * FROM submissions WHERE task_id = ? AND student_id = ? ORDER BY attempt",
            (task_id, student_id))
        return [self._sub(r) for r in rows]

    def for_group(self, group_id) -> list:
        rows = self.db.query(
            "SELECT s.* FROM submissions s JOIN tasks t ON t.id = s.task_id"
            " WHERE t.group_id = ? ORDER BY s.id", (group_id,))
        return [self._sub(r) for r in rows]

    def recent_for_student(self, student_id, limit=10) -> list:
        rows = self.db.query(
            "SELECT s.*, t.title AS title FROM submissions s JOIN tasks t ON t.id = s.task_id"
            " WHERE s.student_id = ? ORDER BY s.id DESC LIMIT ?", (student_id, limit))
        return [dict(self._sub(r).__dict__, title=r["title"]) for r in rows]


class NotificationRepository:
    def __init__(self, db: Database):
        self.db = db

    def add(self, user_id, text):
        self.db.execute("INSERT INTO notifications (user_id, text) VALUES (?, ?)",
                        (user_id, text))

    def for_user(self, user_id, limit=30) -> list:
        rows = self.db.query(
            "SELECT * FROM notifications WHERE user_id = ? ORDER BY id DESC LIMIT ?",
            (user_id, limit))
        return [Notification(r["id"], r["user_id"], r["text"], bool(r["is_read"]),
                             r["created_at"]) for r in rows]

    def mark_all_read(self, user_id):
        self.db.execute("UPDATE notifications SET is_read = 1 WHERE user_id = ?", (user_id,))


class AttendanceRepository:
    def __init__(self, db: Database):
        self.db = db

    def set(self, group_id, student_id, day, present):
        self.db.execute(
            "INSERT INTO attendance (group_id, student_id, day, present) VALUES (?, ?, ?, ?)"
            " ON CONFLICT (group_id, student_id, day) DO UPDATE SET present = excluded.present",
            (group_id, student_id, day, int(present)))

    def for_group(self, group_id) -> list:
        rows = self.db.query(
            "SELECT * FROM attendance WHERE group_id = ? ORDER BY day", (group_id,))
        return [dict(r) for r in rows]

    def for_student(self, student_id) -> list:
        rows = self.db.query(
            "SELECT * FROM attendance WHERE student_id = ? ORDER BY day DESC", (student_id,))
        return [dict(r) for r in rows]
