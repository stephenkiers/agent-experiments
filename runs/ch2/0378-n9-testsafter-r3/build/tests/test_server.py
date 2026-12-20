"""One run of the real server over HTTP, including timed work with no request made."""
import glob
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

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


class ServerTest(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.data = os.path.join(folder.name, "new")
        try:
            with socket.socket() as probe:
                probe.bind(("127.0.0.1", 0))
                port = probe.getsockname()[1]
        except PermissionError:
            self.skipTest("this machine does not allow listening on a port")
        self.base = f"http://127.0.0.1:{port}"
        env = {**os.environ, "PORT": str(port), "DATA_DIR": self.data,
               "ORGANISER_EMAIL": "boss@example.org"}
        env.pop("MAIL_SENDER", None)
        process = subprocess.Popen([sys.executable, "server.py"], cwd=ROOT, env=env,
                                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        self.addCleanup(process.wait)
        self.addCleanup(process.kill)
        self.wait_for(lambda: self.call("GET", "/health")[0] == 200)

    def call(self, method, path, data=None, session=None):
        request = urllib.request.Request(
            self.base + path, method=method,
            data=None if data is None else json.dumps(data).encode(),
            headers={"Authorization": f"Bearer {session}"} if session else {})
        try:
            with urllib.request.urlopen(request, timeout=5) as response:
                return response.status, json.load(response)
        except urllib.error.HTTPError as error:
            return error.code, json.load(error)
        except urllib.error.URLError:
            return None, None

    def wait_for(self, check):
        deadline = time.time() + 5
        while not check():
            self.assertLess(time.time(), deadline, "timed out")
            time.sleep(0.05)

    def mail(self, kind):
        found = []
        for path in glob.glob(os.path.join(self.data, "outbox", "*.json")):
            with open(path) as handle:
                message = json.load(handle)
            if message["kind"] == kind:
                found.append(message)
        return found

    def clock(self, value):
        with open(os.path.join(self.data, "now.txt"), "w") as handle:
            handle.write(value)

    def test_log_in_sign_up_and_be_reminded(self):
        self.clock("2027-04-01T12:00:00Z")
        self.call("POST", "/login/request", {"email": "boss@example.org"})
        token = self.mail("login")[0]["body"].split("token=")[1].split()[0]
        session = self.call("POST", "/login", {"token": token})[1]["session"]
        status, trip = self.call("POST", "/trips", {
            "title": "Walk", "starts_at": "2027-05-01T08:00:00Z", "places": 5}, session)
        self.assertEqual(status, 201)
        self.call("POST", f"/trips/{trip['id']}/signup", {}, session)
        self.assertEqual(self.mail("reminder"), [])
        self.clock("2027-04-29T08:00:00Z")
        self.wait_for(lambda: len(self.mail("reminder")) == 1)

    def test_refusals_are_json(self):
        self.assertEqual(self.call("GET", "/trips")[0], 401)
        self.assertEqual(self.call("GET", "/nothing")[0], 404)
        self.assertEqual(self.call("OPTIONS", "/trips")[0], 501)
        self.assertEqual(self.call("POST", "/login", ["x"])[0], 400)


if __name__ == "__main__":
    unittest.main()
