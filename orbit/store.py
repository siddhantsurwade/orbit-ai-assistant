"""One SQLite connection per worker. Records and outbox flags commit together."""
import json
import sqlite3
from uuid import uuid4


def record(kind, **fields):
    return dict(id=uuid4().hex, kind=kind, deleted=False, **fields)


def task(title, project="Inbox", due=None, estimate=0, priority="Normal"):
    return record("task", title=title, project=project, due=due, estimate=estimate,
                  priority=priority, status="Open")


def content(row):
    return {k: v for k, v in row.items() if not k.startswith("_")}


class Store:
    def __init__(self, path=":memory:", demo=False):
        self.demo = demo
        self.db = sqlite3.connect(path, timeout=5)
        self.db.executescript("""
            PRAGMA journal_mode=WAL;
            CREATE TABLE IF NOT EXISTS records(id TEXT PRIMARY KEY, kind TEXT, body TEXT);
            CREATE INDEX IF NOT EXISTS by_kind ON records(kind);
            CREATE TABLE IF NOT EXISTS prefs(name TEXT PRIMARY KEY, value TEXT);
        """)

    def pref(self, name, default=None):
        row = self.db.execute("SELECT value FROM prefs WHERE name=?", (name,)).fetchone()
        return json.loads(row[0]) if row else default

    def set(self, name, value):
        self.db.execute("INSERT OR REPLACE INTO prefs VALUES (?,?)", (name, json.dumps(value)))

    def settings(self, **values):
        with self.db:
            for key, value in values.items():
                self.set(key, value)

    def get(self, key):
        row = self.db.execute("SELECT body FROM records WHERE id=?", (key,)).fetchone()
        return json.loads(row[0]) if row else None

    def rows(self, kind, all_rows=False):
        items = self.db.execute("SELECT body FROM records WHERE kind=? ORDER BY rowid", (kind,))
        return [r for (body,) in items if (r := json.loads(body)) and (all_rows or not r["deleted"])]

    def put(self, row):
        self.db.execute("""INSERT INTO records VALUES (?,?,?)
            ON CONFLICT(id) DO UPDATE SET body=excluded.body""",
                        (row["id"], row["kind"], json.dumps(row)))

    def save(self, *rows):
        with self.db:
            for row in rows:
                self.put(row)

    def enabled(self, kind):
        return not self.demo and bool(self.pref({"task": "notion", "session": "google"}.get(kind, "")))

    def mark(self, row):
        if row["kind"] == "task" and (self.enabled("task") or row.get("_remote")):
            row["_dirty"] = True
        if row["kind"] == "session" and row.get("calendar"):
            row["_dirty"] = True
        self.put(row)

    def obsolete(self, row):
        """Expire alerts tied to moved deadlines, completed tasks or removed sessions."""
        previous = self.get(row["id"])
        if not previous or row["kind"] == "alert":
            return []
        return [dict(a, deleted=True) for a in self.rows("alert")
                if (a["task"] == row["id"] and
                    (row["deleted"] or row["status"] == "Done" or
                     a.get("deadline") and previous["due"] != row["due"]))
                or (a.get("session") == row["id"] and
                    (row["deleted"] or previous["start"] != row["start"]))]

    def change(self, *rows):
        group = {a["id"]: a for row in rows for a in self.obsolete(row)}
        group.update((r["id"], r) for r in rows)
        history = []
        with self.db:
            for row in group.values():
                before = self.get(row["id"])
                if before and before.get("_conflict"):
                    raise ValueError("Review the sync conflict first. Type conflicts.")
                history.append([before and content(before), content(row)])
                self.mark(row)
            self.set("undo", history)

    def undo(self):
        history = self.pref("undo")
        if not history:
            return "There’s nothing to undo."
        restore = []
        for before, after in history:
            current = self.get(after["id"])
            if (not current or current.get("_conflict") or current.get("_uncertain")
                    or content(current) != after):
                return "This changed since your edit. Refresh and review it before undoing."
            if current["kind"] == "session" and current["deleted"] and current.get("_removed"):
                return "That event was already removed. Please schedule a new session."
            # Restore the complete snapshot. A merge would leave newly added
            # fields (such as reported minutes) behind after undo.
            metadata = {k: v for k, v in current.items() if k.startswith("_")}
            restore.append({**metadata, **before} if before else dict(current, deleted=True))
        with self.db:
            for row in restore:
                self.mark(row)
            self.set("undo", None)
        waiting = any(r.get("_dirty") for r in restore)
        return "Undone locally." + (" Sync pending." if waiting else "")

    def pending(self):
        return [r for kind in ("task", "session") for r in self.rows(kind, True)
                if r.get("_dirty") or r.get("_conflict") or r.get("_uncertain")]
