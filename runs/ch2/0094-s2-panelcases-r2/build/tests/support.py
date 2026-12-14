"""Runs the real server on a spare port, with a clock the tests can move."""
import datetime as dt
import json
import os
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
BOSS = "boss@example.org"


class ServerCase(unittest.TestCase):
    start_at = "2027-06-01T08:00:00Z"
    env = {}

    def setUp(self):
        self.data = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.data, True)
        self.clock(self.start_at)
        with socket.socket() as probe:
            probe.bind(("127.0.0.1", 0))
            self.port = probe.getsockname()[1]
        self.process = None
        self.start()
        self.addCleanup(self.stop)
        self.sessions = {}
        self.ids = {}
        self.boss = self.login(BOSS)

    def start(self):
        env = dict(os.environ, PORT=str(self.port), DATA_DIR=self.data,
                   ORGANISER_EMAIL=BOSS, **self.env)
        self.process = subprocess.Popen([sys.executable, "server.py"], cwd=ROOT, env=env)
        for _ in range(200):
            try:
                self.call("GET", "/health")
                return
            except OSError:
                time.sleep(0.02)
        self.fail("server did not start")

    def stop(self):
        self.process.kill()
        self.process.wait()

    def clock(self, moment):
        path = os.path.join(self.data, "now.txt")
        with open(path + ".new", "w") as handle:
            handle.write(moment)
        os.replace(path + ".new", path)

    def call(self, method, path, body=None, who=None, expect=None):
        request = urllib.request.Request(
            f"http://127.0.0.1:{self.port}{path}", method=method,
            data=None if body is None else json.dumps(body).encode())
        if who:
            request.add_header("Authorization", "Bearer " + who)
        try:
            with urllib.request.urlopen(request, timeout=5) as reply:
                status, result = reply.status, json.load(reply)
        except urllib.error.HTTPError as error:
            status, result = error.code, json.load(error)
        if expect is None:
            self.assertLess(status, 300, (method, path, result))
        else:
            self.assertEqual(status, expect, (method, path, result))
        return result

    def mail(self, to=None, kind=None):
        folder = os.path.join(self.data, "outbox")
        found = []
        for name in sorted(os.listdir(folder)):
            with open(os.path.join(folder, name), encoding="utf-8") as handle:
                message = json.load(handle)
            if to in (None, message["to"]) and kind in (None, message["kind"]):
                found.append(message)
        return found

    def kinds(self, name, since=0):
        return [m["kind"] for m in self.mail()[since:] if m["to"] == self.address(name)]

    def address(self, name):
        return name.split()[0].lower() + "@example.org"

    def login(self, email):
        self.call("POST", "/login/request", {"email": email})
        link = self.mail(email, "login")[-1]["body"]
        token = link.split("token=")[1].split()[0]
        return self.call("POST", "/login", {"token": token})["session"]

    def join(self, *names):
        for name in names:
            self.ids[name] = self.call(
                "POST", "/members", {"email": self.address(name), "name": name, "phone": "07700"},
                self.boss, 201)["id"]
            self.sessions[name] = self.login(self.address(name))

    def trip(self, places=1, starts_at="2027-06-12T09:00:00Z"):
        return self.call("POST", "/trips", {"title": "Ridge walk", "starts_at": starts_at,
                                            "places": places}, self.boss, 201)["id"]

    def act(self, name, trip, action="signup", expect=None, **body):
        return self.call("POST", f"/trips/{trip}/{action}", body, self.sessions[name], expect)

    def see(self, trip, name=None):
        return self.call("GET", f"/trips/{trip}", who=self.sessions[name] if name else self.boss)

    def status(self, name, trip):
        return self.see(trip, name)["you"]["status"]

    def settle(self):
        """Give the timer a chance to act without any request being made."""
        time.sleep(1.5)
