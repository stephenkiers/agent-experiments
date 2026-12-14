"""Runs the real server on a throwaway data folder and talks to it over HTTP."""

import glob
import json
import os
import re
import shutil
import socket
import subprocess
import sys
import tempfile
import time
import unittest
import urllib.error
import urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ORGANISER = "olive@example.org"
START = "2027-05-01T08:00:00Z"  # a Saturday; 09:00 in London


class ServerTest(unittest.TestCase):
    environment = {}

    def setUp(self):
        self.folder = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.folder, True)
        self.data = os.path.join(self.folder, "data")
        os.makedirs(self.data)
        self.clock("2027-04-01T12:00:00Z")
        self.seen = set()
        with socket.socket() as probe:
            probe.bind(("127.0.0.1", 0))
            self.port = probe.getsockname()[1]
        self.start()
        self.organiser = self.log_in(ORGANISER)

    def start(self):
        env = dict(os.environ, PORT=str(self.port), DATA_DIR=self.data,
                   ORGANISER_EMAIL=ORGANISER, **self.environment)
        self.process = subprocess.Popen([sys.executable, "server.py"], cwd=ROOT, env=env,
                                        stdout=subprocess.DEVNULL)
        self.addCleanup(self.stop, self.process)
        for _ in range(100):
            try:
                if self.call("GET", "/health")[0] == 200:
                    return
            except OSError:
                time.sleep(0.05)
        self.fail("the server did not start")

    def stop(self, process):
        process.terminate()
        process.wait(5)

    def clock(self, text):
        path = os.path.join(self.data, "now.txt")
        with open(path + ".new", "w") as handle:
            handle.write(text)
        os.replace(path + ".new", path)

    def call(self, method, path, body=None, session=None):
        request = urllib.request.Request(f"http://127.0.0.1:{self.port}{path}", method=method)
        if session:
            request.add_header("Authorization", f"Bearer {session}")
        data = None if body is None else json.dumps(body).encode()
        try:
            with urllib.request.urlopen(request, data, timeout=10) as reply:
                return reply.status, json.load(reply)
        except urllib.error.HTTPError as error:
            with error:
                return error.code, json.load(error)

    def ok(self, method, path, body=None, session=None):
        status, reply = self.call(method, path, body, session or self.organiser)
        self.assertLess(status, 300, reply)
        return reply

    def mail(self, kind=None, to=None):
        """Mail not returned before, oldest first."""
        found = []
        for path in sorted(glob.glob(os.path.join(self.data, "outbox", "*.json"))):
            if path in self.seen:
                continue
            with open(path) as handle:
                message = json.load(handle)
            if kind in (None, message["kind"]) and to in (None, message["to"]):
                self.seen.add(path)
                found.append(message)
        return found

    def recipients(self, kind):
        return [message["to"] for message in self.mail(kind)]

    def wait_for_mail(self, kind, count=1):
        found = []
        deadline = time.time() + 3
        while len(found) < count and time.time() < deadline:
            found += self.mail(kind)
            time.sleep(0.05)
        return found

    def log_in(self, email):
        self.call("POST", "/login/request", {"email": email})
        body = self.wait_for_mail("login")[0]["body"]
        token = re.search(r"https://club\.example/login\?token=(\S+)", body)[1]
        status, reply = self.call("POST", "/login", {"token": token})
        self.assertEqual(status, 200, reply)
        return reply["session"]

    def member(self, name, email=None):
        """Add a member and sign them in: (id, session, email)."""
        email = email or name.split()[0].lower() + "@example.org"
        member_id = self.ok("POST", "/members", {"email": email, "name": name, "phone": "07700 900000"})["id"]
        session = self.log_in(email)
        self.mail("welcome")
        return member_id, session, email

    def trip(self, places, starts_at=START):
        return self.ok("POST", "/trips", {"title": "Ridge walk", "starts_at": starts_at,
                                          "places": places})["id"]

    def sign_up(self, trip, member, **body):
        return self.ok("POST", f"/trips/{trip}/signup", body, member[1])

    def drop_out(self, trip, member):
        return self.ok("POST", f"/trips/{trip}/dropout", {}, member[1])

    def me(self, trip, member):
        return self.ok("GET", f"/trips/{trip}", session=member[1])["me"]
