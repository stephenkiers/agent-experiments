"""Drives the whole service inside the test process, with its own data folder and
a fake clock. Requests go through the real HTTP handler over a socket pair, so
no port has to be opened."""
import json
import os
import shutil
import socket
import sys
import tempfile
import threading
import time
import unittest
import http.client

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from club import api, scheduler, settings, startup       # noqa: E402
from club.app import App                                 # noqa: E402

BOSS = "boss@example.org"


class ServerCase(unittest.TestCase):
    env = {}
    config = None

    def setUp(self):
        self.dir = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.dir, True)
        self.data = os.path.join(self.dir, "data")
        os.makedirs(self.data)
        if self.config:
            with open(os.path.join(self.data, "config.json"), "w") as handle:
                json.dump(self.config, handle)
        self.clock("2027-04-01T12:00:00Z")
        self.app = self.halt = None
        self.start()
        self.addCleanup(self.stop)
        self.boss = self.login(BOSS)

    def start(self, **extra):
        env = {"PORT": "0", "DATA_DIR": self.data, "ORGANISER_EMAIL": BOSS, **self.env, **extra}
        self.app = App(settings.load(env))
        startup.prepare(self.app)
        self.halt = scheduler.start(self.app)

    def stop(self):
        if self.app:
            self.halt()
            self.app.db.close()
            self.app = None

    def clock(self, moment):
        path = os.path.join(self.data, "now.txt")
        with open(path + ".new", "w") as handle:
            handle.write(moment)
        os.replace(path + ".new", path)

    def call(self, method, path, body=None, session=None, headers=None):
        headers = dict(headers or {})
        if session:
            headers["Authorization"] = f"Bearer {session}"
        near, far = socket.socketpair()

        def serve():
            with far:
                api.Handler(far, ("test", 0), type("Server", (), {"app": self.app}))

        thread = threading.Thread(target=serve)
        thread.start()
        connection = http.client.HTTPConnection("test")
        connection.sock = near
        near.settimeout(10)
        connection.request(method, path, None if body is None else json.dumps(body), headers)
        response = connection.getresponse()
        reply = response.status, json.load(response)
        connection.close()
        near.close()
        thread.join()
        return reply

    def ok(self, method, path, body=None, session=None, **options):
        status, reply = self.call(method, path, body, session or self.boss, **options)
        self.assertIn(status, (200, 201), reply)
        return reply

    def mail(self, kind=None, to=None):
        folder = os.path.join(self.data, "outbox")
        found = []
        for name in sorted(os.listdir(folder)):
            with open(os.path.join(folder, name)) as handle:
                message = json.load(handle)
            if kind in (None, message["kind"]) and to in (None, message["to"]):
                found.append(message)
        return found

    def login(self, address):
        self.call("POST", "/login/request", {"email": address})
        token = self.mail("login", address)[-1]["body"].split("token=")[1].split()[0]
        return self.call("POST", "/login", {"token": token})[1]["session"]

    def member(self, name, **extra):
        address = name.split()[0].lower() + "@example.org"
        member_id = self.ok("POST", "/members",
                            {"email": address, "name": name, "phone": "0700", **extra})["id"]
        return member_id, address, self.login(address)

    def trip(self, places=1, starts_at="2027-05-01T08:00:00Z"):
        return self.ok("POST", "/trips", {"title": "Ridge walk", "starts_at": starts_at,
                                          "places": places})["id"]

    def signup(self, trip, member, **body):
        return self.ok("POST", f"/trips/{trip}/signup", body, member[2])

    def show(self, trip, member=None):
        return self.ok("GET", f"/trips/{trip}", session=member[2] if member else None)

    def eventually(self, condition):
        deadline = time.time() + 2
        while not condition():
            self.assertLess(time.time(), deadline, "not within 2 seconds")
            time.sleep(0.05)
