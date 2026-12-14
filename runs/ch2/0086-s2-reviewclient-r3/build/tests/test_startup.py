"""What stops the server from starting. These need no open port."""

from __future__ import annotations

import os
import shutil
import subprocess
import sys
import tempfile
import unittest

from support import BOSS, ROOT, ServiceCase


class StartupTest(unittest.TestCase):
    def setUp(self) -> None:
        self.data = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.data, ignore_errors=True)

    def refuses(self, expected: str, config: str = "{}", port: str = "8000") -> None:
        with open(os.path.join(self.data, "config.json"), "w", encoding="utf-8") as handle:
            handle.write(config)
        env = dict(os.environ, PORT=port, DATA_DIR=self.data, ORGANISER_EMAIL=BOSS)
        done = subprocess.run([sys.executable, "server.py"], cwd=ROOT, env=env, capture_output=True,
                              text=True, timeout=20)
        self.assertNotEqual(done.returncode, 0)
        lines = done.stderr.strip().splitlines()
        self.assertEqual(len(lines), 1, done.stderr)
        self.assertIn(expected, lines[0])

    def test_stray_comma(self) -> None:
        self.refuses("not valid JSON", '{"reminder_days": 3,}')

    def test_misspelled_setting(self) -> None:
        self.refuses("'remider_days'", '{"remider_days": 3}')

    def test_wrong_type(self) -> None:
        self.refuses("reminder_days", '{"reminder_days": "3"}')

    def test_unknown_timezone(self) -> None:
        self.refuses("timezone", '{"timezone": "Europe/Londn"}')

    def test_bad_port(self) -> None:
        self.refuses("PORT", port="eighty")


class BrokenWhileRunningTest(ServiceCase):
    def test_requests_are_refused_rather_than_using_defaults(self) -> None:
        self.write("config.json", "{,}")
        status, body = self.call("GET", "/trips", session=self.boss)
        self.assertEqual(status, 503)
        self.assertIn("request_id", body)
        self.write("config.json", "{}")
        self.assertEqual(self.call("GET", "/trips", session=self.boss)[0], 200)
