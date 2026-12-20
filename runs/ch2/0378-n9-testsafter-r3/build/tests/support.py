"""A club in a temporary folder, driven through the API without a network."""
import json
import os
import shutil
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from club import api, timed  # noqa: E402
from club.core import Club  # noqa: E402
from club.errors import Refused  # noqa: E402

BOSS = "boss@example.org"


class ClubTest(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.dir)
        previous = os.environ.get("DATA_DIR")
        os.environ["DATA_DIR"] = self.dir
        self.addCleanup(lambda: os.environ.pop("DATA_DIR") if previous is None
                        else os.environ.__setitem__("DATA_DIR", previous))
        self.clock("2027-04-01T12:00:00Z")
        self.start()
        self.boss = self.login(BOSS)

    def start(self):
        self.club = Club(self.dir, BOSS)
        self.addCleanup(self.club.db.close)

    def clock(self, value):
        with open(os.path.join(self.dir, "now.txt"), "w") as handle:
            handle.write(value)

    def tick(self, value):
        self.clock(value)
        timed.run_due(self.club)
        self.club.mail.kick()

    def call(self, method, path, session=None, data=None, query=None):
        request = api.Request(data or {}, query or {}, session)
        try:
            return api.handle(self.club, method, path, request)
        except Refused as refusal:
            return refusal.status, {"error": refusal.code}

    def ok(self, method, path, session=None, data=None, query=None):
        status, body = self.call(method, path, session, data, query)
        self.assertIn(status, (200, 201), body)
        return body

    def mail(self, kind=None, to=None):
        folder = os.path.join(self.dir, "outbox")
        found = []
        for name in sorted(os.listdir(folder)) if os.path.isdir(folder) else []:
            with open(os.path.join(folder, name), encoding="utf-8") as handle:
                message = json.load(handle)
            if kind in (None, message["kind"]) and to in (None, message["to"]):
                found.append(message)
        return found

    def login(self, address):
        self.ok("POST", "/login/request", data={"email": address})
        token = self.mail("login", address)[-1]["body"].split("token=")[1].split()[0]
        return self.ok("POST", "/login", data={"token": token})["session"]

    def member(self, first, **extra):
        """Adds a member and logs them in. Returns (id, session)."""
        address = f"{first.lower()}@example.org"
        data = {"email": address, "name": f"{first} Smith", "phone": "0700", **extra}
        member_id = self.ok("POST", "/members", self.boss, data)["id"]
        return member_id, self.login(address)

    def trip(self, places=1, starts_at="2027-05-01T08:00:00Z"):
        return self.ok("POST", "/trips", self.boss,
                       {"title": "Pen y Fan", "starts_at": starts_at, "places": places})["id"]

    def signup(self, trip, member, guest=None):
        data = {"guest_name": guest} if guest else {}
        return self.ok("POST", f"/trips/{trip}/signup", member[1], data)

    def dropout(self, trip, member):
        return self.ok("POST", f"/trips/{trip}/dropout", member[1])

    def show(self, trip, session):
        return self.ok("GET", f"/trips/{trip}", session)
