"""A club in a temporary folder, called through the web layer's routes without opening a port."""

import json
import tempfile
import unittest
from pathlib import Path

from club.office import Caller
from club.refusals import Refusal
from club.startup import open_club
from club.web import _routes

HOME = Path(__file__).resolve().parent.parent
BOSS = "boss@example.org"
NOW = "2027-01-01T12:00:00Z"
LATER = "2027-05-01T08:00:00Z"


class ClubTest(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.folder = Path(folder.name)
        self.open(self.folder / "data")

    def open(self, data_dir, **extra):
        data_dir.mkdir(exist_ok=True)
        (data_dir / "now.txt").write_text(NOW)
        environ = {"DATA_DIR": str(data_dir), "ORGANISER_EMAIL": BOSS, "AUTH": "header", **extra}
        self.office, _ = open_club(environ, HOME)
        self.routes = _routes(self.office)

    def call(self, method, path, body=None, who=BOSS):
        """(status, reply), as the server would answer."""
        for route_method, pattern, handler in self.routes:
            found = pattern.fullmatch(path)
            if found and route_method == method:
                try:
                    result = handler(Caller(None, who), body or {}, {}, *map(int, found.groups()))
                except Refusal as refusal:
                    return refusal.status, {"message": refusal.message}
                result = result if isinstance(result, tuple) else (200, result)
                return result[0], json.loads(json.dumps(result[1]))
        self.fail(f"no route for {method} {path}")

    def member(self, email, organiser=False):
        status, reply = self.call("POST", "/members", {"email": email, "name": "Mary Jones", "organiser": organiser})
        self.assertEqual(status, 201)
        return reply["id"]

    def trip(self, **fields):
        body = {"title": "Ridge walk", "starts_at": LATER, "places": 5, **fields}
        status, reply = self.call("POST", "/trips", body)
        self.assertEqual(status, 201, reply)
        return reply["id"]

    def show(self, trip_id, who=BOSS):
        return self.call("GET", f"/trips/{trip_id}", who=who)[1]
