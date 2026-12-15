"""Test harness: runs the real request code in-process (no socket) against a temp DATA_DIR."""
import glob
import json
import os
import shutil
import tempfile
import unittest

from club import api, members, scheduler
from club.clock import Clock
from club.config import Config
from club.context import Context
from club.mail import outbox_sender
from club.store import Store

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
START = "2027-05-01T08:00:00Z"


class ClubTest(unittest.TestCase):
    config = None  # optional dict written to config.json before start

    def setUp(self):
        self.dir = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.dir, True)
        if self.config:
            with open(os.path.join(self.dir, "config.json"), "w") as handle:
                json.dump(self.config, handle)
        self.set_time("2027-04-01T09:00:00Z")
        self.start()
        self.boss = self.login("boss@example.com")

    def start(self, sender=None):
        self.ctx = Context(self.dir, Config.load(self.dir), Store(self.dir), Clock(self.dir),
                           sender or outbox_sender(self.dir), os.path.join(ROOT, "templates"))
        members.ensure_first_organiser(self.ctx, "boss@example.com")
        self.ctx.store.commit()
        scheduler.tick(self.ctx)

    def set_time(self, text):
        with open(os.path.join(self.dir, "now.txt"), "w") as handle:
            handle.write(text)

    def tick(self):
        scheduler.tick(self.ctx)

    def call(self, method, path, body=None, session=None, expect=None):
        header = f"Bearer {session}" if session else None
        status, reply = api.dispatch(self.ctx, method, path, header, json.dumps(body or {}))
        if expect is not None:
            self.assertEqual(status, expect, f"{method} {path} -> {status} {reply}")
        return status, reply

    def mails(self, to=None, kind=None):
        found = []
        for name in sorted(glob.glob(os.path.join(self.dir, "outbox", "*.json"))):
            with open(name) as handle:
                mail = json.load(handle)
            if (to is None or mail["to"] == to) and (kind is None or mail["kind"] == kind):
                found.append(mail)
        return found

    def login(self, email):
        self.call("POST", "/login/request", {"email": email}, expect=200)
        link = self.mails(to=email, kind="login")[-1]["body"]
        token = link.split("token=")[1].split()[0]
        return self.call("POST", "/login", {"token": token}, expect=200)[1]["session"]

    def add_member(self, name, email=None, organiser=False, phone="07000 000000"):
        email = email or f"{name.split()[0].lower()}@example.com"
        _, reply = self.call("POST", "/members", {"email": email, "name": name, "phone": phone,
                                                  "organiser": organiser}, self.boss, 201)
        return reply["id"], self.login(email)

    def add_trip(self, places=2, starts_at=START, title="Hill walk"):
        _, reply = self.call("POST", "/trips", {"title": title, "starts_at": starts_at,
                                                "places": places}, self.boss, 201)
        return reply["id"]

    def signup(self, trip, session, expect=200, **body):
        return self.call("POST", f"/trips/{trip}/signup", body, session, expect)[1]

    def dropout(self, trip, session, expect=200, **body):
        return self.call("POST", f"/trips/{trip}/dropout", body, session, expect)[1]

    def trip(self, trip, session=None):
        return self.call("GET", f"/trips/{trip}", None, session or self.boss, 200)[1]
