"""Runs the app in-process against a temporary DATA_DIR with a controlled clock."""
import json
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from club.api import dispatch  # noqa: E402
from club.app import App  # noqa: E402
from club.errors import Refused  # noqa: E402

ORGANISER = "boss@example.org"
START = "2027-05-10T08:00:00Z"
EARLY = "2027-05-01T12:00:00Z"  # before any reminder for START
LATE = "2027-05-09T12:00:00Z"   # inside the 24-hour window


class ClubTest(unittest.TestCase):
    config = {}
    sender = None

    def setUp(self):
        self.data = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.data)
        (self.data / "config.json").write_text(json.dumps(self.config))
        self.at(EARLY)
        self.open_app()
        self.boss = self.login(ORGANISER)

    def open_app(self):
        self.app = App(self.data, ORGANISER, self.sender)
        self.addCleanup(self.app.close)

    def at(self, moment):
        (self.data / "now.txt").write_text(moment)

    def call(self, method, path, session="", body=None):
        status, reply = dispatch(self.app, method, path, session, body or {})
        self.app.mailer.deliver_due()  # no background threads in tests
        return reply

    def refused(self, code, *args, **kwargs):
        with self.assertRaises(Refused) as caught:
            self.call(*args, **kwargs)
        self.assertEqual(caught.exception.code, code)

    def tick(self):
        self.app.tick()
        self.app.mailer.deliver_due()

    def mail(self, kind=None, to=None):
        files = sorted((self.data / "outbox").glob("*.json"))
        messages = [json.loads(f.read_text()) for f in files]
        return [m for m in messages
                if kind in (None, m["kind"]) and to in (None, m["to"])]

    def login(self, email):
        self.call("POST", "/login/request", body={"email": email})
        token = self.mail("login", email)[-1]["body"].split("token=")[1].split()[0]
        return self.call("POST", "/login", body={"token": token})["session"]

    def member(self, name, **extra):
        email = name.split()[0].lower() + "@example.org"
        member_id = self.call("POST", "/members", self.boss,
                              {"email": email, "name": name, "phone": "0123", **extra})["id"]
        session = self.login(email)
        return {"id": member_id, "email": email, "session": session}

    def trip(self, places=1, starts_at=START):
        return self.call("POST", "/trips", self.boss,
                         {"title": "Ridge walk", "starts_at": starts_at, "places": places})["id"]

    def signup(self, who, trip, **body):
        return self.call("POST", f"/trips/{trip}/signup", who["session"], body)

    def dropout(self, who, trip):
        return self.call("POST", f"/trips/{trip}/dropout", who["session"])

    def me(self, who, trip):
        return self.call("GET", f"/trips/{trip}", who["session"])["me"]
