"""Starts the real server, to check the HTTP layer and the background threads."""
import json
import os
import socket
import subprocess
import sys
import tempfile
import time
import unittest
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


class RealServer(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.data = Path(temp.name) / "data"
        with socket.socket() as probe:
            try:
                probe.bind(("127.0.0.1", 0))
            except PermissionError:
                self.skipTest("this machine does not allow listening on a local port")
            port = probe.getsockname()[1]
        self.url = f"http://127.0.0.1:{port}"
        env = {**os.environ, "PORT": str(port), "DATA_DIR": str(self.data),
               "ORGANISER_EMAIL": "boss@example.org"}
        env.pop("MAIL_SENDER", None)
        server = subprocess.Popen([sys.executable, "server.py"], cwd=ROOT, env=env)
        self.addCleanup(server.wait)
        self.addCleanup(server.terminate)
        self.wait_for(lambda: self.request("GET", "/health")[0] == 200)

    def wait_for(self, check):
        deadline = time.time() + 5
        while True:
            try:
                result = check()
                if result:
                    return result
            except (OSError, IndexError):
                pass
            self.assertLess(time.time(), deadline, "timed out")
            time.sleep(0.05)

    def request(self, method, path, body=None, session=None, raw=None):
        data = raw if raw is not None else json.dumps(body).encode() if body else None
        headers = {"Authorization": f"Bearer {session}"} if session else {}
        request = urllib.request.Request(self.url + path, data, headers, method=method)
        try:
            with urllib.request.urlopen(request, timeout=5) as response:
                return response.status, json.load(response)
        except urllib.error.HTTPError as error:
            with error:
                return error.code, json.load(error)

    def mail(self, kind):
        return [m for m in (json.loads(f.read_text()) for f in (self.data / "outbox").glob("*.json"))
                if m["kind"] == kind]

    def test_login_book_and_timed_reminder(self):
        (self.data / "now.txt").write_text("2027-05-01T12:00:00Z")
        self.assertEqual(self.request("POST", "/login/request", {"email": "boss@example.org"}),
                         (200, {}))
        token = self.mail("login")[0]["body"].split("token=")[1].split()[0]
        session = self.request("POST", "/login", {"token": token})[1]["session"]
        status, trip = self.request("POST", "/trips", {
            "title": "Ridge", "starts_at": "2027-05-10T08:00:00Z", "places": 2}, session)
        self.assertEqual(status, 201)
        self.request("POST", f"/trips/{trip['id']}/signup", session=session)
        (self.data / "now.txt").write_text("2027-05-08T08:00:00Z")
        self.wait_for(lambda: self.mail("reminder"))  # with no request made

    def test_refusals_are_json(self):
        self.assertEqual(self.request("GET", "/trips")[0], 401)
        self.assertEqual(self.request("GET", "/nothing")[0], 404)
        status, reply = self.request("POST", "/login", raw=b"{oops")
        self.assertEqual((status, reply["error"]), (400, "invalid_request"))


if __name__ == "__main__":
    unittest.main()
