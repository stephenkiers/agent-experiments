"""Test club: a running service that tests drive only through HTTP, now.txt and the outbox.

Where local ports may be bound, `python3 server.py` is started as a real process. Some
sandboxes forbid that; there the same request handler is driven over a socket pair
inside the test process. FULL_SERVER says which of the two is in use.
"""

import http.client
import io
import json
import logging
import os
import shutil
import socket
import subprocess
import sys
import tempfile
import threading
import time
import unittest
import urllib.parse
from datetime import datetime, timedelta, timezone

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ORGANISER = "sam@club.example"

# Saturday 6 February 2027 at 10:00 (winter, so club time equals UTC).
SATURDAY = "2027-02-06T10:00:00Z"
NEXT_SATURDAY = "2027-02-13T10:00:00Z"
EARLY = "2027-01-20T12:00:00Z"
TUESDAY = "2027-02-02T12:00:00Z"
THURSDAY = "2027-02-04T12:00:00Z"
FRIDAY_0900 = "2027-02-05T09:00:00Z"
FRIDAY_1500 = "2027-02-05T15:00:00Z"


def can_bind():
    try:
        with socket.socket() as probe:
            probe.bind(("127.0.0.1", 0))
        return True
    except PermissionError:
        return False


FULL_SERVER = can_bind()


def later(iso, **delta):
    moment = datetime.strptime(iso, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc)
    return (moment + timedelta(**delta)).strftime("%Y-%m-%dT%H:%M:%SZ")


class Person:
    def __init__(self, club, email, member_id, session):
        self.club, self.email, self.id, self.session = club, email, member_id, session

    def call(self, method, path, body=None, expect=None):
        return self.club.call(method, path, body, self.session, expect)

    def signup(self, trip, **body):
        return self.call("POST", f"/trips/{trip}/signup", body, 200)

    def dropout(self, trip, **body):
        return self.call("POST", f"/trips/{trip}/dropout", body, 200)

    def accept(self, trip, expect=200, **body):
        return self.call("POST", f"/trips/{trip}/accept", body, expect)

    def mails(self, kind=None):
        return self.club.mails(self.email, kind)


class Club:
    def __init__(self, test, now=EARLY, config=None, start=True):
        self.dir = tempfile.mkdtemp(prefix="club-test-")
        self.data = os.path.join(self.dir, "data")
        os.makedirs(self.data)
        self.log_path = os.path.join(self.dir, "server.log")
        self.process = self.app = None
        self.env = {"DATA_DIR": self.data, "ORGANISER_EMAIL": ORGANISER}
        self.mark = set()
        test.addCleanup(self.close)
        self.set_now(now, wait=False)
        if config is not None:
            with open(os.path.join(self.data, "config.json"), "w") as handle:
                json.dump(config, handle)
        if start:
            self.start()
            self.sam = self.login(ORGANISER)

    # -- lifecycle -------------------------------------------------------
    def start(self):
        if FULL_SERVER:
            with socket.socket() as probe:
                probe.bind(("127.0.0.1", 0))
                self.port = probe.getsockname()[1]
            with open(self.log_path, "ab") as log:
                self.process = subprocess.Popen(
                    [sys.executable, "server.py"], cwd=ROOT, stdout=log, stderr=log,
                    env={**os.environ, **self.env, "PORT": str(self.port)})
            deadline = time.time() + 10
            while True:
                try:
                    if self.raw("GET", "/health")[0] == 200:
                        return
                except OSError:
                    pass
                if time.time() > deadline or self.process.poll() is not None:
                    raise AssertionError("server did not start: " + self.log())
                time.sleep(0.05)
        else:
            if ROOT not in sys.path:
                sys.path.insert(0, ROOT)
            import server
            self.log_handler = logging.FileHandler(self.log_path)
            logging.getLogger("club").addHandler(self.log_handler)
            logging.getLogger("club").propagate = False
            self.app = server.create_app(self.env)
            self.app.start()

    def stop(self):
        if self.process:
            self.process.terminate()
            self.process.wait(timeout=10)
            self.process = None
        if self.app:
            self.app.stop()
            self.app = None
            logging.getLogger("club").removeHandler(self.log_handler)
            self.log_handler.close()

    def close(self):
        self.stop()
        shutil.rmtree(self.dir, ignore_errors=True)

    def log(self):
        with open(self.log_path) as handle:
            return handle.read()

    # -- HTTP ------------------------------------------------------------
    def raw(self, method, path, body=None, session=None):
        headers = {"Content-Type": "application/json", "Connection": "close"}
        if session:
            headers["Authorization"] = f"Bearer {session}"
        payload = None if body is None else json.dumps(body).encode()
        thread = None
        if FULL_SERVER:
            connection = http.client.HTTPConnection("127.0.0.1", self.port, timeout=10)
        else:
            from club.web import make_handler
            handler = make_handler(self.app)
            ours, theirs = socket.socketpair()

            def serve():
                with theirs:
                    handler(theirs, ("127.0.0.1", 0), None)

            thread = threading.Thread(target=serve)
            thread.start()
            connection = http.client.HTTPConnection("127.0.0.1", 1, timeout=10)
            connection.sock = ours
        try:
            connection.request(method, path, payload, headers)
            response = connection.getresponse()
            return response.status, json.loads(response.read() or b"null")
        finally:
            connection.close()
            if thread:
                thread.join()

    def call(self, method, path, body=None, session=None, expect=None):
        status, reply = self.raw(method, path, body, session)
        if expect is not None and status != expect:
            raise AssertionError(f"{method} {path} gave {status} {reply}, expected {expect}")
        return reply

    # -- clock and mail --------------------------------------------------
    def set_now(self, iso, wait=True):
        path = os.path.join(self.data, "now.txt")
        with open(path + ".tmp", "w") as handle:
            handle.write(iso)
        os.replace(path + ".tmp", path)
        if wait:
            time.sleep(0.8)  # timed work must happen on its own

    def all_mail(self):
        box = os.path.join(self.data, "outbox")
        if not os.path.isdir(box):
            return []
        found = []
        for name in sorted(os.listdir(box)):
            if name.endswith(".json"):
                with open(os.path.join(box, name)) as handle:
                    found.append({**json.load(handle), "file": name})
        return found

    def mails(self, to=None, kind=None):
        """Mail sent since the last call to forget_mail()."""
        return [m for m in self.all_mail() if m["file"] not in self.mark
                and (to is None or m["to"] == to) and (kind is None or m["kind"] == kind)]

    def forget_mail(self):
        self.mark = {m["file"] for m in self.all_mail()}

    # -- people and trips ------------------------------------------------
    def token_for(self, email):
        before = len([m for m in self.all_mail() if m["to"] == email and m["kind"] == "login"])
        self.call("POST", "/login/request", {"email": email}, expect=200)
        links = [m for m in self.all_mail() if m["to"] == email and m["kind"] == "login"]
        if len(links) != before + 1:
            raise AssertionError(f"no login mail for {email}")
        word = next(w for w in links[-1]["body"].split() if "/login?token=" in w)
        return urllib.parse.parse_qs(urllib.parse.urlparse(word).query)["token"][0]

    def login(self, email):
        reply = self.call("POST", "/login", {"token": self.token_for(email)}, expect=200)
        return Person(self, email, reply["member_id"], reply["session"])

    def member(self, name, email=None, phone="", organiser=False):
        email = email or name.split()[0].lower() + "@club.example"
        self.sam.call("POST", "/members", {"email": email, "name": name, "phone": phone,
                                           "organiser": organiser}, 201)
        return self.login(email)

    def members(self, *names):
        return [self.member(name) for name in names]

    def trip(self, title="Ridge walk", starts_at=SATURDAY, places=1):
        return self.sam.call("POST", "/trips", {"title": title, "starts_at": starts_at,
                                                "places": places}, 201)["id"]

    def view(self, trip, person=None):
        return (person or self.sam).call("GET", f"/trips/{trip}", expect=200)

    def going(self, trip):
        return [p["member_id"] for p in self.view(trip)["going"]]

    def waiting(self, trip):
        return [p["member_id"] for p in self.view(trip)["waiting"]]

    def history(self):
        return self.sam.call("GET", "/log", expect=200)["log"]


class ClubTest(unittest.TestCase):
    def kinds(self, person):
        return [m["kind"] for m in person.mails()]

    def one_mail(self, person):
        mails = person.mails()
        self.assertEqual(len(mails), 1, [(m["kind"], m["body"]) for m in mails])
        return mails[0]
