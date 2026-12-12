"""Accounts, and saved data surviving a server that is killed without warning."""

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
SECRET = ["red", "blue", "green", "yellow"]


class SavedDataTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.data = os.path.join(temp.name, "not", "there", "yet")
        with socket.socket() as probe:
            probe.bind(("127.0.0.1", 0))
            self.port = probe.getsockname()[1]
        self.process = None
        self.addCleanup(self.kill)
        self.start()

    def start(self):
        env = dict(os.environ, PORT=str(self.port), HOST="127.0.0.1",
                   DATA_DIR=self.data)
        self.process = subprocess.Popen(
            [str(RUN)], env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        for _ in range(200):
            try:
                self.request("GET", "/health")
                return
            except OSError:
                time.sleep(0.05)
        self.fail("server did not start")

    def kill(self):
        self.process.kill()
        self.process.wait()

    def restart(self):
        self.kill()
        self.start()

    def request(self, method, path, body=None, token=None):
        connection = HTTPConnection("127.0.0.1", self.port, timeout=10)
        headers = {"Authorization": "Bearer " + token} if token else {}
        try:
            connection.request(
                method, path, None if body is None else json.dumps(body), headers)
            response = connection.getresponse()
            return response.status, json.loads(response.read())
        finally:
            connection.close()

    def ok(self, *args, **kwargs):
        status, result = self.request(*args, **kwargs)
        self.assertIn(status, (200, 201), result)
        return result

    def account(self, username, password="pass"):
        return self.request(
            "POST", "/accounts", {"username": username, "password": password})

    def log_in(self, username, password="pass"):
        return self.request(
            "POST", "/login", {"username": username, "password": password})

    def test_accounts(self):
        status, ada = self.account("Ada")
        self.assertEqual((status, ada["name"]), (201, "Ada"))
        self.assertEqual(self.account("aDA")[0], 409)
        for username, password in (("ab", "pass"), ("a" * 21, "pass"), ("a b", "pass"),
                                   ("Bob\n", "pass"), (None, "pass"),
                                   ("Bob", "abc"), ("Bob", None), ("Bob", 1234)):
            with self.subTest(username=username, password=password):
                self.assertEqual(self.account(username, password)[0], 400)
        for username, password in (("Ada", "PASS"), ("Nobody", "pass"), (None, None)):
            self.assertEqual(self.log_in(username, password)[0], 401)
        status, again = self.log_in("ADA")
        self.assertEqual((status, again["playerId"], again["name"]),
                         (200, ada["playerId"], "Ada"))
        self.assertNotEqual(again["token"], ada["token"])
        guest = self.ok("POST", "/players", {"name": "Ada"})
        self.restart()
        for token in (ada["token"], again["token"]):
            self.assertEqual(
                self.ok("GET", "/me", token=token),
                {"playerId": ada["playerId"], "name": "Ada", "account": True})
        self.assertEqual(
            self.ok("GET", "/me", token=guest["token"]),
            {"playerId": guest["playerId"], "name": "Ada", "account": False})
        self.assertEqual(self.log_in("ada")[1]["playerId"], ada["playerId"])
        self.assertEqual(self.account("ada")[0], 409)
        self.assertEqual(self.request("GET", "/me")[0], 401)
        self.assertEqual(self.request("GET", "/me/duels")[0], 401)

    def test_log_out_ends_only_that_token(self):
        first = self.account("Ada")[1]["token"]
        second = self.log_in("Ada")[1]["token"]
        guest = self.ok("POST", "/players", {"name": "Guest"})["token"]
        for token in (first, guest):
            self.assertEqual(self.ok("POST", "/logout", token=token), {"ok": True})
        for _ in range(2):  # before and after a restart
            for token in (first, guest, None):
                self.assertEqual(self.request("GET", "/me", token=token)[0], 401)
                self.assertEqual(self.request("POST", "/logout", token=token)[0], 401)
            self.ok("GET", "/me", token=second)
            self.restart()
        again = self.log_in("Ada")[1]["token"]
        self.assertNotEqual(again, first)
        self.ok("GET", "/me", token=again)

    def test_nothing_plain_is_saved(self):
        token = self.account("Ada", "very-secret-word")[1]["token"]
        self.kill()
        for file in Path(self.data).iterdir():
            content = file.read_bytes()
            self.assertNotIn(b"very-secret-word", content)
            self.assertNotIn(token.encode(), content)

    def test_games_belong_to_their_player(self):
        ada = self.account("Ada")[1]
        guest = self.ok("POST", "/players", {"name": "Guest"})
        anonymous = self.ok("POST", "/games")
        self.assertIsNone(anonymous["owner"])
        mine = [self.ok("POST", "/games", token=ada["token"]) for _ in range(2)]
        self.assertEqual(mine[0]["owner"], ada["playerId"])
        path = "/games/" + mine[0]["id"]
        calls = (("GET", path, None),
                 ("POST", path + "/guesses", {"guess": SECRET}),
                 ("POST", path + "/hint", None))
        self.restart()
        for method, url, body in calls:
            for token, expected in ((None, 401), ("nonsense", 401),
                                    (guest["token"], 403)):
                with self.subTest(url=url, token=token):
                    self.assertEqual(
                        self.request(method, url, body, token=token)[0], expected)
        self.assertEqual(self.request("POST", "/games", token="nonsense")[0], 401)
        self.assertEqual(self.request("GET", "/me/games")[0], 401)
        self.assertEqual(
            self.ok("GET", "/me/games", token=ada["token"]), {"games": mine})
        self.assertEqual(
            self.ok("GET", "/me/games", token=guest["token"]), {"games": []})
        for token in (None, "nonsense", guest["token"]):
            self.ok("GET", "/games/" + anonymous["id"], token=token)
        for method, url, body in reversed(calls):
            self.ok(method, url, body, token=ada["token"])

    def test_duels_and_games_survive_every_step(self):
        host = self.account("Ada")[1]["token"]
        joiner = self.ok("POST", "/players", {"name": "Guest"})["token"]
        first = self.ok("POST", "/duels", token=host)["id"]
        second = self.ok("POST", "/duels", token=host)["id"]
        game = self.ok("POST", "/games")["id"]
        path = "/duels/" + first

        def snapshot():
            return (self.ok("GET", "/me/duels", token=host),
                    self.ok("GET", "/me/duels", token=joiner),
                    self.ok("GET", "/lobby", token=host),
                    self.ok("GET", "/games/" + game))

        def step(action, body=None, token=None):
            self.ok("POST", action, body, token=token)
            before = snapshot()
            self.restart()
            self.assertEqual(snapshot(), before)

        step("/games/" + game + "/guesses", {"guess": SECRET})
        step(path + "/join", token=joiner)
        step(path + "/secret", {"secret": SECRET}, host)
        step(path + "/secret", {"secret": SECRET}, joiner)
        step(path + "/guesses", {"guess": SECRET}, joiner)
        step(path + "/guesses", {"guess": ["red"] * 4}, host)

        step("/duels/" + second + "/join", token=joiner)
        step("/duels/" + second + "/forfeit", token=joiner)

        duels = self.ok("GET", "/me/duels", token=host)["duels"]
        self.assertEqual([d["id"] for d in duels], [first, second])
        self.assertEqual(duels[0], self.ok("GET", path, token=host))
        self.assertEqual(duels[0]["status"], "finished")
        self.assertEqual(duels[0]["winner"], duels[0]["players"][1]["playerId"])
        self.assertEqual(duels[1]["forfeitedBy"], duels[1]["players"][1]["playerId"])
        self.assertEqual(
            len(self.ok("GET", "/me/duels", token=joiner)["duels"]), 2)


if __name__ == "__main__":
    unittest.main()
