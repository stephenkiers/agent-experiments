"""Accounts and saved data, checked against a real server that gets killed."""

import json
import os
import socket
import subprocess
import tempfile
import time
import unittest
from http.client import HTTPConnection
from pathlib import Path

RUN = Path(__file__).resolve().parent.parent / "run.sh"
CODE = ["red", "red", "blue", "green"]


class SavedDataTest(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.data_dir = Path(folder.name) / "not" / "there yet"
        with socket.socket() as probe:
            probe.bind(("127.0.0.1", 0))
            self.port = probe.getsockname()[1]
        self.server = None
        self.addCleanup(self.kill)
        self.start()

    def start(self):
        env = {**os.environ, "HOST": "127.0.0.1", "PORT": str(self.port), "DATA_DIR": str(self.data_dir)}
        self.server = subprocess.Popen(
            [str(RUN)], env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL
        )
        for _ in range(200):
            try:
                self.call("GET", "/health")
                return
            except OSError:
                time.sleep(0.05)
        self.fail("server did not start")

    def kill(self):
        if self.server:
            self.server.kill()
            self.server.wait()

    def restart(self):
        self.kill()
        self.start()

    def call(self, method, path, player=None, body=None):
        connection = HTTPConnection("127.0.0.1", self.port, timeout=10)
        headers = {"Authorization": f"Bearer {player['token']}"} if player else {}
        connection.request(method, path, None if body is None else json.dumps(body), headers)
        response = connection.getresponse()
        result = response.status, json.loads(response.read())
        connection.close()
        return result

    def ok(self, method, path, player=None, body=None):
        status, result = self.call(method, path, player, body)
        self.assertIn(status, (200, 201), result)
        return result

    def test_accounts(self):
        login = {"username": "Ada_1", "password": "pass word"}
        first = self.ok("POST", "/accounts", body=login)
        self.assertEqual(first["name"], "Ada_1")
        for body, status in (
            ({"username": "ADA_1", "password": "other"}, 409),
            ({"username": "ab", "password": "good"}, 400),
            ({"username": "a b c", "password": "good"}, 400),
            ({"username": "Bob", "password": "abc"}, 400),
            ({"username": "Bob"}, 400),
        ):
            self.assertEqual(self.call("POST", "/accounts", body=body)[0], status, body)

        self.restart()
        second = self.ok("POST", "/login", body={**login, "username": "ada_1"})
        self.assertEqual((second["playerId"], second["name"]), (first["playerId"], "Ada_1"))
        self.assertNotEqual(second["token"], first["token"])
        for player in (first, second):
            self.assertEqual(
                self.ok("GET", "/me", player),
                {"playerId": first["playerId"], "name": "Ada_1", "account": True},
            )
        for body in ({**login, "password": "wrong"}, {**login, "username": "nobody"}, {}):
            self.assertEqual(self.call("POST", "/login", body=body)[0], 401)

        saved = b"".join(p.read_bytes() for p in self.data_dir.iterdir())
        for secret in (login["password"], first["token"], second["token"]):
            self.assertNotIn(secret.encode(), saved)

    def test_log_out(self):
        login = {"username": "Ada", "password": "pass word"}
        first = self.ok("POST", "/accounts", body=login)
        second = self.ok("POST", "/login", body=login)
        guest = self.ok("POST", "/players", body={"name": "Ben"})
        for player in (first, guest):
            self.assertEqual(self.ok("POST", "/logout", player), {"ok": True})

        def check():
            for player in (first, guest):
                self.assertEqual(self.call("GET", "/me", player)[0], 401)
                self.assertEqual(self.call("POST", "/logout", player)[0], 401)
            self.ok("GET", "/me", second)

        check()
        self.restart()
        check()
        self.assertEqual(self.call("POST", "/logout")[0], 401)
        self.ok("GET", "/me", self.ok("POST", "/login", body=login))

    def test_games_and_duels_survive_being_killed(self):
        ann = self.ok("POST", "/accounts", body={"username": "Ann", "password": "1234"})
        ben = self.ok("POST", "/players", body={"name": "Ben 🦊"})
        game = self.ok("POST", "/games")
        self.ok("POST", f"/games/{game['id']}/guesses", body={"guess": CODE})
        first = self.ok("POST", "/duels", ann)["id"]
        second = self.ok("POST", "/duels", ben)["id"]
        self.ok("POST", f"/duels/{second}/join", ann)

        def snapshot():
            return (
                self.ok("GET", f"/games/{game['id']}"),
                self.ok("GET", "/me/duels", ann),
                self.ok("GET", "/me/duels", ben),
                self.ok("GET", "/lobby", ben),
                self.ok("GET", "/me", ben),
            )

        def check_restart():
            before = snapshot()
            self.restart()
            self.assertEqual(snapshot(), before)

        check_restart()
        self.assertEqual([d["id"] for d in snapshot()[1]["duels"]], [first, second])
        self.assertEqual([d["id"] for d in snapshot()[2]["duels"]], [second])
        url = f"/duels/{second}"
        self.ok("POST", url + "/secret", ben, {"secret": CODE})
        check_restart()
        self.ok("POST", url + "/secret", ann, {"secret": CODE})
        check_restart()
        self.ok("POST", url + "/guesses", ann, {"guess": ["purple"] * 4})
        check_restart()
        self.ok("POST", url + "/guesses", ben, {"guess": CODE})
        check_restart()
        self.assertEqual(self.ok("GET", url, ann)["status"], "finished")


if __name__ == "__main__":
    unittest.main()
