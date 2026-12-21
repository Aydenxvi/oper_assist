"""SQLite unit of work. Every action is applied to one consistent snapshot."""
from contextlib import contextmanager
from pathlib import Path
import sqlite3
from time import time

from .routing import LANGUAGES, load_engine, plan, python_match
from .seed import seed

SCHEMA = Path(__file__).with_name("schema.sql")
TEAM_SQL = """
    SELECT a.id, a.name, a.capacity, a.online,
           (SELECT count(*) FROM tickets t
            WHERE t.agent_id = a.id AND t.resolved IS NULL) AS load,
           (SELECT group_concat(language) FROM skills WHERE agent_id = a.id) AS languages
      FROM agents a ORDER BY a.id
"""
INBOX_SQL = """
    SELECT *, CASE WHEN resolved IS NOT NULL THEN 'resolved'
                   WHEN agent_id IS NOT NULL THEN 'assigned'
                   ELSE 'waiting' END AS status
      FROM tickets
     ORDER BY CASE priority WHEN 'urgent' THEN 0 WHEN 'normal' THEN 1 ELSE 2 END,
              created, id
"""


class Problem(Exception):
    def __init__(self, status, detail):
        self.status = status
        super().__init__(detail)


def field(data, name, limit):
    value = data.get(name)
    if not isinstance(value, str) or not 1 <= len(value.strip()) <= limit:
        raise Problem(400, f"{name.capitalize()} must be 1–{limit} characters.")
    if any(ord(c) < 32 and c not in "\n\t\r" or 0xD800 <= ord(c) <= 0xDFFF for c in value):
        raise Problem(400, f"Invalid characters in {name}.")
    return value.strip()


class Desk:
    def __init__(self, path, mode="auto"):
        self.path = path
        self.match = load_engine(mode)
        self.engine = "Python" if self.match is python_match else "C17"
        with self.connection() as db:
            db.executescript(SCHEMA.read_text(encoding="utf-8"))
            db.execute("BEGIN IMMEDIATE")
            if not db.execute("SELECT 1 FROM state").fetchone():
                db.execute("INSERT INTO state VALUES (1,0)")
                seed(db)

    @contextmanager
    def connection(self):
        db = sqlite3.connect(self.path, isolation_level=None, timeout=5)
        db.row_factory = sqlite3.Row
        try:
            db.execute("PRAGMA foreign_keys = ON")
            yield db
            db.commit()
        except Exception:
            db.rollback()
            raise
        finally:
            db.close()

    @staticmethod
    def revision(db):
        return db.execute("SELECT revision FROM state WHERE one=1").fetchone()[0]

    def snapshot(self, db):
        agents = [dict(row) for row in db.execute(TEAM_SQL)]
        for a in agents:
            a["languages"] = sorted(a["languages"].split(","))
            a["online"] = bool(a["online"])
        tickets = [dict(row) for row in db.execute(INBOX_SQL)]
        return {"revision": self.revision(db), "engine": self.engine,
                "agents": agents, "tickets": tickets, "plan": plan(agents, tickets, self.match)}

    def board(self):
        with self.connection() as db:
            db.execute("BEGIN")
            return self.snapshot(db)

    @contextmanager
    def change(self, data):
        expected = data.get("revision")
        if type(expected) is not int or expected < 0:
            raise Problem(400, "Supply the revision displayed on the board.")
        with self.connection() as db:
            # Take the write lock *before* reading capacity or comparing versions.
            db.execute("BEGIN IMMEDIATE")
            if expected != self.revision(db):
                raise Problem(409, "The queue changed. Review the latest board and try again.")
            yield db
            db.execute("UPDATE state SET revision = revision + 1 WHERE one=1")

    def create(self, data):
        customer = field(data, "customer", 60)
        subject = field(data, "subject", 100)
        message = field(data, "message", 1000)
        language = field(data, "language", 2)
        priority = field(data, "priority", 8)
        if language not in LANGUAGES or priority not in ("urgent", "normal", "low"):
            raise Problem(400, "Unknown language or priority.")
        with self.change(data) as db:
            cursor = db.execute(
                """INSERT INTO tickets (customer,subject,message,language,priority,created)
                   VALUES (?,?,?,?,?,?)""",
                (customer, subject, message, language, priority, int(time())),
            )
            return {"ticket": cursor.lastrowid}

    def dispatch(self, data):
        with self.change(data) as db:
            # Never trust a list of agent IDs sent by a client.
            rows = [p for p in self.snapshot(db)["plan"] if p["agent"] is not None]
            if not rows:
                raise Problem(409, "No eligible free slots.")
            now = int(time())
            for row in rows:
                db.execute(
                    """UPDATE tickets SET agent_id=?, assigned=max(?,created)
                       WHERE id=? AND agent_id IS NULL""",
                    (row["agent"], now, row["ticket"]),
                )
            return {"assigned": len(rows)}

    def availability(self, key, data):
        online = data.get("online")
        if type(online) is not bool:
            raise Problem(400, "Online must be a boolean.")
        with self.change(data) as db:
            if not db.execute("UPDATE agents SET online=? WHERE id=?", (online, key)).rowcount:
                raise Problem(404, "Agent not found.")
            return {"online": online}

    def resolve(self, key, data):
        note = field(data, "resolution", 500)
        with self.change(data) as db:
            row = db.execute("SELECT assigned,resolved FROM tickets WHERE id=?", (key,)).fetchone()
            if not row:
                raise Problem(404, "Ticket not found.")
            if row["assigned"] is None or row["resolved"] is not None:
                raise Problem(409, "Only assigned tickets can be resolved.")
            db.execute("UPDATE tickets SET resolved=max(?,assigned), resolution=? WHERE id=?",
                       (int(time()), note, key))
            return {"ticket": key}
