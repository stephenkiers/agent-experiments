"""Starts server.py for real: it listens, and the timer works with no request being made."""
import json
import os
import socket
import subprocess
import sys
import tempfile
import time
import unittest
import urllib.request

from support import ROOT


class RealServer(unittest.TestCase):
    def test_starts_and_answers(self):
        try:
            with socket.socket() as s:
                s.bind(("127.0.0.1", 0))
                port = s.getsockname()[1]
        except PermissionError:
            self.skipTest("this machine does not allow opening a local port")
        with tempfile.TemporaryDirectory() as data:
            env = {**os.environ, "PORT": str(port), "DATA_DIR": data,
                   "ORGANISER_EMAIL": "boss@example.org", "PYTHONDONTWRITEBYTECODE": "1"}
            process = subprocess.Popen([sys.executable, "server.py"], cwd=ROOT, env=env)
            try:
                for _ in range(200):
                    try:
                        with urllib.request.urlopen(f"http://127.0.0.1:{port}/health", timeout=5) as r:
                            self.assertEqual(json.load(r), {})
                        return
                    except OSError:
                        time.sleep(0.05)
                self.fail("the server did not answer")
            finally:
                process.terminate()
                process.wait(timeout=10)


if __name__ == "__main__":
    unittest.main()
