"""`python3 server.py` itself. Skipped where local ports aren't allowed (some sandboxes)."""
import json
import os
import socket
import subprocess
import sys
import tempfile
import time
import unittest
import urllib.request

from support import CHIEF, ROOT


def spare_port():
    try:
        with socket.socket() as probe:
            probe.bind(("127.0.0.1", 0))
            return probe.getsockname()[1]
    except PermissionError:
        return None


class Startup(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.data = os.path.join(folder.name, "not-there-yet")

    def environment(self, port):
        env = {**os.environ, "PORT": str(port), "DATA_DIR": self.data, "ORGANISER_EMAIL": CHIEF}
        env.pop("MAIL_SENDER", None)
        return env

    def test_bad_settings_stop_the_server_with_a_reason(self):
        os.makedirs(self.data)
        with open(os.path.join(self.data, "config.json"), "w") as handle:
            json.dump({"reminder_hour": 25}, handle)
        result = subprocess.run([sys.executable, "server.py"], cwd=ROOT, env=self.environment(1),
                                capture_output=True, text=True, timeout=20)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("reminder_hour", result.stderr)

    def test_starts_and_answers(self):
        port = spare_port()
        if port is None:
            self.skipTest("this machine doesn't allow opening a local port")
        process = subprocess.Popen([sys.executable, "server.py"], cwd=ROOT,
                                   env=self.environment(port))
        self.addCleanup(process.wait, 10)
        self.addCleanup(process.terminate)
        for _ in range(200):
            try:
                with urllib.request.urlopen(f"http://127.0.0.1:{port}/health", timeout=5) as reply:
                    self.assertEqual(reply.status, 200)
                    return
            except OSError:
                time.sleep(0.05)
        self.fail("the server did not answer")


if __name__ == "__main__":
    unittest.main()
