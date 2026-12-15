"""End to end over a real socket: starts `python3 server.py` and calls it as the contract describes.

Needs permission to listen on 127.0.0.1. In a sandbox that blocks local binding this fails
with "Operation not permitted"; tests/test_club.py covers the same rules without sockets.
"""

import json
import os
import re
import socket
import subprocess
import sys
import tempfile
import time
import unittest
import urllib.error
import urllib.request

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def free_port():
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return sock.getsockname()[1]


class RealServer(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.data_dir = os.path.join(temp.name, "data")
        self.port = free_port()
        self.base = f"http://127.0.0.1:{self.port}"
        log = open(os.path.join(temp.name, "stdout.txt"), "w", encoding="utf-8")
        self.addCleanup(log.close)
        env = {**os.environ, "PORT": str(self.port), "DATA_DIR": self.data_dir,
               "ORGANISER_EMAIL": "org@example.com"}
        self.proc = subprocess.Popen([sys.executable, "-B", "server.py"], cwd=REPO, env=env,
                                     stdout=log, stderr=subprocess.STDOUT)
        self.addCleanup(self._stop)
        self._wait_for_health()
        with open(os.path.join(self.data_dir, "now.txt"), "w", encoding="utf-8") as handle:
            handle.write("2027-04-01T12:00:00Z\n")

    def _stop(self):
        self.proc.terminate()
        self.proc.wait(timeout=10)

    def _wait_for_health(self):
        deadline = time.time() + 15
        while time.time() < deadline:
            try:
                status, _ = self.call("GET", "/health")
                if status == 200:
                    return
            except OSError:
                pass
            time.sleep(0.1)
        self.fail("the server did not answer /health within 15 seconds")

    def call(self, method, path, body=None, session=None):
        data = json.dumps(body).encode("utf-8") if body is not None else None
        request = urllib.request.Request(self.base + path, data=data, method=method)
        if data is not None:
            request.add_header("Content-Type", "application/json")
        if session:
            request.add_header("Authorization", f"Bearer {session}")
        try:
            with urllib.request.urlopen(request, timeout=10) as response:
                return response.status, json.loads(response.read() or b"{}")
        except urllib.error.HTTPError as error:
            return error.code, json.loads(error.read() or b"{}")

    def test_login_then_list_trips(self):
        status, body = self.call("POST", "/login/request", {"email": "org@example.com"})
        self.assertEqual((status, body), (200, {}))
        outbox = os.path.join(self.data_dir, "outbox")
        deadline = time.time() + 5
        while not os.path.isdir(outbox) and time.time() < deadline:
            time.sleep(0.05)
        mails = []
        for name in os.listdir(outbox):
            with open(os.path.join(outbox, name), encoding="utf-8") as handle:
                mails.append(json.load(handle))
        token = re.search(r"token=([A-Za-z0-9_\-]+)", mails[0]["body"]).group(1)
        status, body = self.call("POST", "/login", {"token": token})
        self.assertEqual(status, 200)
        self.assertTrue(body["organiser"])
        status, body = self.call("GET", "/trips", session=body["session"])
        self.assertEqual((status, body), (200, {"trips": []}))

    def test_refusals_are_json_with_error_and_message(self):
        status, body = self.call("GET", "/trips")
        self.assertEqual(status, 401)
        self.assertIn("message", body)
        status, body = self.call("GET", "/nowhere")
        self.assertEqual((status, body["error"]), (404, "not_found"))


if __name__ == "__main__":
    unittest.main()
