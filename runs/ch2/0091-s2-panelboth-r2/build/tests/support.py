"""Run a real server in a temporary folder and talk to it."""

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
sys.path.insert(0, ROOT)
ORGANISER = "olive@example.org"
START = "2027-05-01T08:00:00Z"
TRIP = "2027-05-20T09:00:00Z"
IN_LATE_WINDOW = "2027-05-19T12:00:00Z"


def free_port():
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return sock.getsockname()[1]


class Server:
    def __init__(self, data_dir, **env):
        self.data = data_dir
        self.port = free_port()
        self.env = dict(os.environ, PORT=str(self.port), DATA_DIR=data_dir,
                        ORGANISER_EMAIL=ORGANISER, **env)
        self.process = None

    def start(self):
        self.process = subprocess.Popen([sys.executable, "server.py"], cwd=ROOT, env=self.env,
                                        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        for _ in range(200):
            if self.process.poll() is not None:
                break
            try:
                if self.call("GET", "/health")[0] == 200:
                    return
            except OSError:
                time.sleep(0.05)
        raise RuntimeError("server did not start")

    def stop(self):
        if self.process:
            self.process.kill()
            self.process.wait()
            self.process = None

    def call(self, method, path, body=None, session=None):
        request = urllib.request.Request(
            f"http://127.0.0.1:{self.port}{path}", method=method,
            data=None if body is None else json.dumps(body).encode())
        if session:
            request.add_header("Authorization", "Bearer " + session)
        try:
            with urllib.request.urlopen(request, timeout=10) as response:
                return response.status, json.load(response)
        except urllib.error.HTTPError as error:
            with error:
                return error.code, json.load(error)

    def clock(self, when):
        os.makedirs(self.data, exist_ok=True)
        with open(os.path.join(self.data, "now.txt"), "w") as handle:
            handle.write(when)

    def outbox(self, kind=None, to=None):
        folder = os.path.join(self.data, "outbox")
        messages = []
        for name in sorted(os.listdir(folder)):
            with open(os.path.join(folder, name), encoding="utf-8") as handle:
                messages.append(json.load(handle))
        return [m for m in messages
                if (kind is None or m["kind"] == kind) and (to is None or m["to"] == to)]

    def login(self, email):
        self.call("POST", "/login/request", {"email": email})
        link = self.outbox("login", email)[-1]["body"]
        token = re.search(r"https://club\.example/login\?token=(\S+)", link)[1]
        return self.call("POST", "/login", {"token": token})[1]["session"]


class ClubTest(unittest.TestCase):
    config = None

    def setUp(self):
        self.folder = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.folder, ignore_errors=True)
        self.server = self.new_server("data", config=self.config)
        self.boss = self.server.login(ORGANISER)

    def new_server(self, name, config=None, start=True, **env):
        server = Server(os.path.join(self.folder, name), **env)
        server.clock(START)
        if config is not None:
            with open(os.path.join(server.data, "config.json"), "w") as handle:
                json.dump(config, handle)
        if start:
            server.start()
            self.addCleanup(server.stop)
        return server

    def ok(self, method, path, body=None, session=None, status=200):
        got, reply = self.server.call(method, path, body, session or self.boss)
        self.assertEqual(got, status, (method, path, reply))
        return reply

    def refused(self, status, code, method, path, body=None, session=None):
        reply = self.ok(method, path, body, session, status)
        self.assertEqual(reply["error"], code, reply)
        self.assertTrue(reply["message"])

    def member(self, name):
        email = name.split()[0].lower() + "@example.org"
        member_id = self.ok("POST", "/members", {"email": email, "name": name, "phone": "0700 1"},
                            status=201)["id"]
        return member_id, email, self.server.login(email)

    def trip(self, places=1, starts_at=TRIP, title="Ridge walk"):
        return self.ok("POST", "/trips", {"title": title, "starts_at": starts_at,
                                          "places": places}, status=201)["id"]

    def signup(self, trip, who, **body):
        return self.ok("POST", f"/trips/{trip}/signup", body, who[2])

    def show(self, trip, who=None):
        return self.ok("GET", f"/trips/{trip}", session=who[2] if who else None)

    def wait_for(self, check):
        deadline = time.time() + 2
        while not check():
            self.assertLess(time.time(), deadline, "nothing happened within 2 seconds")
            time.sleep(0.05)
