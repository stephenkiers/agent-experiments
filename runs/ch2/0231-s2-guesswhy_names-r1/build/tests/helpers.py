"""Start the real server in a temporary folder and talk to it over HTTP."""

import json
import os
import socket
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BOSS = "boss@example.org"


def free_port():
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return sock.getsockname()[1]


class Server:
    def __init__(self, data_dir=None, config=None, extra_env=None):
        self.dir = Path(data_dir or tempfile.mkdtemp())
        self.extra_env = extra_env or {}
        if config is not None:
            self.dir.mkdir(parents=True, exist_ok=True)
            (self.dir / "config.json").write_text(json.dumps(config))
        self.set_time("2027-05-01T08:00:00Z")
        self.proc = None
        self.start()

    def start(self):
        if os.environ.get("CLUB_TEST_INPROCESS"):
            return self._start_in_process()
        self.port = free_port()
        env = dict(os.environ, PORT=str(self.port), DATA_DIR=str(self.dir), ORGANISER_EMAIL=BOSS, **self.extra_env)
        self.proc = subprocess.Popen([sys.executable, str(ROOT / "server.py")], env=env, cwd=ROOT,
                                     stderr=subprocess.PIPE)
        for _ in range(100):
            try:
                if self.call("GET", "/health")[0] == 200:
                    return
            except OSError:
                time.sleep(0.05)
        raise RuntimeError("server did not start")

    def _start_in_process(self):
        """Same app and request handler as server.py, minus the socket (for sandboxes that forbid one)."""
        from club.api import Api
        from club.app import App
        os.environ.update(DATA_DIR=str(self.dir))
        for path in self.extra_env.get("PYTHONPATH", "").split(os.pathsep):
            if path and path not in sys.path:
                sys.path.insert(0, path)
        app = App(self.dir, ROOT / "templates", BOSS, self.extra_env.get("MAIL_SENDER"))
        self.api = Api(app)
        self.proc = None
        self.stop_timed_work = app.start_timed_work()

    def stop(self):
        if self.proc is None:
            self.stop_timed_work.set()
            return
        self.proc.terminate()
        self.proc.wait(5)
        self.proc.stderr.close()

    def set_time(self, text):
        self.dir.mkdir(parents=True, exist_ok=True)
        (self.dir / "now.txt").write_text(text)

    def call(self, method, path, body=None, session=None):
        if self.proc is None:
            raw = "" if body is None else json.dumps(body)
            status, payload = self.api.handle(method, path, f"Bearer {session}" if session else None, raw)
            return status, json.loads(json.dumps(payload))
        data = None if body is None else json.dumps(body).encode()
        request = urllib.request.Request(f"http://127.0.0.1:{self.port}{path}", data=data, method=method)
        if session:
            request.add_header("Authorization", f"Bearer {session}")
        try:
            with urllib.request.urlopen(request) as reply:
                return reply.status, json.loads(reply.read())
        except urllib.error.HTTPError as error:
            return error.code, json.loads(error.read())

    def mails(self, **match):
        out = []
        for path in sorted((self.dir / "outbox").glob("*.json")) if (self.dir / "outbox").exists() else []:
            mail = json.loads(path.read_text())
            if all(mail.get(k) == v for k, v in match.items()):
                out.append(mail)
        return out

    def login(self, email):
        before = len(self.mails(kind="login", to=email))
        self.call("POST", "/login/request", {"email": email})
        mail = self.mails(kind="login", to=email)[before]
        token = mail["body"].split("token=")[1].split()[0]
        status, reply = self.call("POST", "/login", {"token": token})
        assert status == 200, reply
        return reply["session"]

    def wait_for(self, condition, seconds=3):
        end = time.time() + seconds
        while time.time() < end:
            if condition():
                return True
            time.sleep(0.05)
        return False
