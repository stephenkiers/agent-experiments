"""A club on a temporary folder, driven through the real routing without a socket."""
import json
import shutil
import sys
import tempfile
import unittest
from datetime import datetime, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from club import members, web  # noqa: E402
from club.app import App  # noqa: E402
from club.common import Refused, format_time, log, parse_time  # noqa: E402

BOSS = "boss@example.org"


class ClubTest(unittest.TestCase):
    def setUp(self):
        self.data = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.data)
        self.clock("2027-04-01T12:00:00Z")
        self.app = App(self.data)
        log.handlers = log.handlers[:1]     # errors.log only, keep test output quiet
        log.propagate = False
        self.addCleanup(self.app.db.close)
        with self.app.work() as work:
            members.seed_first_organiser(work, BOSS)
        self.boss = self.login(BOSS)

    def clock(self, when):
        (self.data / "now.txt").write_text(when)

    def forward(self, **amount):
        now = parse_time((self.data / "now.txt").read_text())
        self.clock(format_time(now + timedelta(**amount)))
        self.app.tick()
        self.app.mailer.flush()

    def call(self, method, path, session=None, body=None, expect=None):
        headers = {"Authorization": f"Bearer {session}"} if session else {}
        raw = json.dumps(body).encode() if body is not None else b""
        try:
            status, reply = web.dispatch(self.app, method, path, headers, raw)
        except Refused as refusal:
            status, reply = refusal.status, {"message": refusal.message}
        if expect is None:
            self.assertLess(status, 300, reply)
        else:
            self.assertEqual(status, expect, reply)
        return reply

    def outbox(self, kind=None, to=None):
        mails = [json.loads(p.read_text()) for p in sorted((self.data / "outbox").glob("*.json"))]
        return [m for m in mails
                if (kind is None or m["kind"] == kind) and (to is None or m["to"] == to)]

    def login(self, email):
        self.call("POST", "/login/request", body={"email": email})
        link = self.outbox("login", email)[-1]["body"]
        token = link.split("token=")[1].split()[0]
        return self.call("POST", "/login", body={"token": token})["session"]

    def member(self, name):
        """Add a member and log them in. Returns (id, email, session)."""
        email = name.split()[0].lower() + "@example.org"
        member_id = self.call("POST", "/members", self.boss,
                              {"email": email, "name": name, "phone": "07700"})["id"]
        return member_id, email, self.login(email)

    def trip(self, places=1, starts_at="2027-05-01T08:00:00Z"):
        return self.call("POST", "/trips", self.boss,
                         {"title": "Ridge", "starts_at": starts_at, "places": places})["id"]

    def signup(self, trip, who, **body):
        return self.call("POST", f"/trips/{trip}/signup", who[2], body)

    def drop(self, trip, who):
        return self.call("POST", f"/trips/{trip}/dropout", who[2])

    def me(self, trip, who):
        return self.call("GET", f"/trips/{trip}", who[2])["me"]
