"""Drives the app in-process: real request handling and storage, no sockets or threads."""
import glob
import json
import logging
import os
import shutil
import tempfile
import unittest
from datetime import timedelta

from club.app import App
from club.clock import from_iso, to_iso
from club.web import dispatch

logging.disable(logging.CRITICAL)

CHAIR = "chair@club.org"
START = "2027-05-01T08:00:00Z"
# Saturday 15 May 2027, 10:00 in London.
WALK = "2027-05-15T09:00:00Z"


class ClubTest(unittest.TestCase):
    def setUp(self):
        self.data = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.data)
        self.set_time(START)
        self.app = App(self.data, CHAIR)
        self.addCleanup(self.app.db.conn.close)
        self.seen = set()
        self.chair = self.log_in(CHAIR)
        self.ids, self.sessions = {}, {}

    # ---- time

    def set_time(self, when):
        with open(os.path.join(self.data, "now.txt"), "w") as handle:
            handle.write(when)
        if hasattr(self, "app"):
            self.tick()

    def before(self, hours, start=WALK):
        self.set_time(to_iso(from_iso(start) - timedelta(hours=hours)))

    def tick(self):
        self.app.run_due()
        self.app.delivery.deliver_pending()

    # ---- calls

    def call(self, method, path, session=None, body=None, status=None):
        headers = {"Authorization": f"Bearer {session}"} if session else {}
        raw = json.dumps(body).encode() if body is not None else b""
        code, reply = dispatch(self.app, method, path, headers, raw)
        self.app.delivery.deliver_pending()
        if status is None:
            self.assertLess(code, 300, f"{method} {path}: {reply}")
        else:
            self.assertEqual(code, status, f"{method} {path}: {reply}")
        return reply

    def mail(self):
        """Emails written since the last call, in order."""
        new = []
        for path in sorted(glob.glob(os.path.join(self.data, "outbox", "*.json"))):
            if path not in self.seen:
                self.seen.add(path)
                with open(path) as handle:
                    new.append(json.load(handle))
        return new

    def mail_to(self, name, mail=None):
        return [m for m in (self.mail() if mail is None else mail) if m["to"] == f"{name.lower()}@example.com"]

    def kinds(self, mail):
        return sorted((m["to"].split("@")[0], m["kind"]) for m in mail)

    def log_in(self, email):
        self.call("POST", "/login/request", body={"email": email})
        link = [m for m in self.mail() if m["kind"] == "login"][-1]["body"]
        token = link.split("token=")[1].split()[0]
        return self.call("POST", "/login", body={"token": token})["session"]

    def add(self, *names, organiser=False):
        for name in names:
            email = f"{name.lower()}@example.com"
            reply = self.call("POST", "/members", self.chair, {
                "email": email, "name": f"{name} Smith", "phone": f"07-{name}", "organiser": organiser}, 201)
            self.ids[name] = reply["id"]
            self.sessions[name] = self.log_in(email)

    def walk(self, places, starts_at=WALK, title="Hill Walk"):
        return self.call("POST", "/trips", self.chair,
                         {"title": title, "starts_at": starts_at, "places": places}, 201)["id"]

    def signup(self, name, trip, status=None, **body):
        return self.call("POST", f"/trips/{trip}/signup", self.sessions[name], body, status)

    def dropout(self, name, trip, status=None, **body):
        return self.call("POST", f"/trips/{trip}/dropout", self.sessions[name], body, status)

    def accept(self, name, trip, status=None):
        return self.call("POST", f"/trips/{trip}/accept", self.sessions[name], {}, status)

    def view(self, trip, name=None):
        return self.call("GET", f"/trips/{trip}", self.sessions[name] if name else self.chair)

    def names(self, trip, key="going"):
        return [p["name"].split()[0] for p in self.view(trip)[key]]

    def break_mail(self):
        """A file where the outbox folder should be makes every send fail."""
        outbox = os.path.join(self.data, "outbox")
        os.rename(outbox, outbox + ".kept")
        open(outbox, "w").close()

    def mend_mail(self):
        outbox = os.path.join(self.data, "outbox")
        os.remove(outbox)
        os.rename(outbox + ".kept", outbox)
        self.app.delivery._retry.clear()
        self.tick()
