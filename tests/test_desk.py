import concurrent.futures
import json
from pathlib import Path
import sqlite3
import tempfile
import threading
import unittest
from urllib.error import HTTPError
from urllib.request import Request, urlopen

from oper.store import Desk, Problem
from run import make_server


def sample():
    return {"revision": 0, "customer": "O'Neil", "subject": "Тил тандоо",
            "message": "Кыргыз тилин кантип тандайм?", "language": "ky", "priority": "urgent"}


class DeskTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.path = Path(folder.name) / "test.sqlite3"
        self.desk = Desk(self.path)

    def test_demo_and_more_capacity(self):
        board = self.desk.board()
        self.assertEqual([p["agent"] for p in board["plan"]], [2, 1, 4, 3, 3, None, None])
        self.desk.availability(5, {"revision": 0, "online": True})
        self.assertEqual(self.desk.dispatch({"revision": 1}), {"assigned": 7})
        self.assertEqual(self.desk.board()["plan"], [])

    def test_no_coverage_and_pausing_preserves_active_work(self):
        self.desk.availability(1, {"revision": 0, "online": False})
        current = self.desk.board()
        self.assertEqual(current["agents"][0]["load"], 1)
        self.assertEqual(current["plan"][1]["reason"], "no_coverage")

    def test_dispatch_uses_server_plan_and_resolving_releases_a_slot(self):
        self.desk.dispatch({"revision": 0, "plan": [{"ticket": 1048, "agent": 2}]})
        board = self.desk.board()
        self.assertEqual(next(t["agent_id"] for t in board["tickets"] if t["id"] == 1048), 1)
        self.assertTrue(all(row["reason"] == "at_capacity" for row in board["plan"]))
        data = {"revision": 1, "resolution": "Updated the invitation."}
        self.desk.resolve(1048, data)
        self.assertEqual(self.desk.board()["plan"][0]["agent"], 1)
        with self.assertRaises(Problem):
            self.desk.resolve(1048, dict(data, revision=2))
        with self.assertRaises(Problem):
            self.desk.resolve(1052, dict(data, revision=2))

    def test_new_ticket_round_trip_and_order(self):
        key = self.desk.create(sample())["ticket"]
        board = Desk(self.path).board()
        self.assertEqual(board["tickets"][2]["message"], sample()["message"])
        self.assertEqual(board["plan"][2]["ticket"], key)
        self.assertEqual(board["revision"], 1)

    def test_stale_preview_rejected(self):
        self.desk.create(sample())
        with self.assertRaises(Problem) as error:
            self.desk.dispatch({"revision": 0})
        self.assertEqual(error.exception.status, 409)
        self.assertEqual(len(self.desk.board()["plan"]), 8)

    def test_two_dispatchers_only_one_commit(self):
        barrier = threading.Barrier(2)

        def dispatch(_):
            barrier.wait(timeout=5)
            try:
                return self.desk.dispatch({"revision": 0})["assigned"]
            except Problem as error:
                return error.status

        with concurrent.futures.ThreadPoolExecutor(max_workers=2) as pool:
            self.assertEqual(sorted(pool.map(dispatch, range(2))), [5, 409])
        board = self.desk.board()
        self.assertEqual(board["revision"], 1)
        self.assertEqual([a["load"] for a in board["agents"]], [2, 2, 3, 2, 0])

    def test_rollback_after_mid_batch_error(self):
        with self.desk.connection() as db:
            db.execute("""CREATE TRIGGER test_failure BEFORE UPDATE ON tickets
                          WHEN NEW.id=1049 BEGIN SELECT RAISE(ABORT, 'test'); END""")
        before = self.desk.board()
        with self.assertRaises(sqlite3.IntegrityError):
            self.desk.dispatch({"revision": 0})
        self.assertEqual(self.desk.board(), before)

    def test_skill_enforced_by_database(self):
        with self.assertRaises(sqlite3.IntegrityError), self.desk.connection() as db:
            db.execute("UPDATE tickets SET agent_id=2, assigned=created WHERE id=1048")

    def test_bad_input_has_no_side_effects(self):
        for key, value in [("priority", "important"), ("language", "xx"), ("customer", " "),
                           ("message", "x" * 1001), ("revision", False), ("subject", "\x00")]:
            with self.assertRaises(Problem):
                self.desk.create({**sample(), key: value})
        self.assertEqual(self.desk.board()["revision"], 0)


class HTTPTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        folder = tempfile.TemporaryDirectory()
        cls.addClassCleanup(folder.cleanup)
        server = make_server(0, Desk(Path(folder.name) / "test.sqlite3"))
        cls.addClassCleanup(server.server_close)
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        cls.addClassCleanup(thread.join)
        cls.addClassCleanup(server.shutdown)
        cls.root = f"http://127.0.0.1:{server.server_port}"

    def call(self, path, data=None, **headers):
        if isinstance(data, dict):
            data = json.dumps(data).encode()
        request = Request(self.root + path, data=data, headers={"Content-Type": "application/json", **headers})
        try:
            response = urlopen(request, timeout=4)
        except HTTPError as error:
            response = error
        with response:
            return response.status, json.load(response)

    def test_api_lifecycle(self):
        status, board = self.call("/api/board")
        self.assertEqual(status, 200)
        version = board["revision"]
        self.assertEqual(self.call("/api/tickets", dict(sample(), revision=version))[0], 201)
        self.assertEqual(self.call("/api/dispatch", {"revision": version})[0], 409)
        self.assertEqual(self.call("/api/dispatch", {"revision": version + 1})[0], 200)
        note = {"revision": version + 2, "resolution": "Invitation renewed"}
        self.assertEqual(self.call("/api/tickets/1048/resolve", note)[0], 200)
        state = {"revision": version + 3, "online": True}
        self.assertEqual(self.call("/api/agents/5", state)[0], 200)

    def test_rejects_invalid_requests(self):
        self.assertEqual(self.call("/api/dispatch", b"[]")[0], 400)
        self.assertEqual(self.call("/api/dispatch", b"{")[0], 400)
        self.assertEqual(self.call("/api/tickets", sample(), Origin="https://example.org")[0], 403)
        self.assertEqual(self.call("/api/tickets", b"0" * 16385)[0], 413)
        self.assertEqual(self.call("/oper/schema.sql")[0], 404)
        self.assertEqual(self.call("/api/board", Host="example.org")[0], 403)
