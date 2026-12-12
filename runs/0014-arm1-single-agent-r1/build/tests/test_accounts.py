"""Checks accounts and saved data over real HTTP, including restarts."""

import pathlib

from . import test_http
from .test_http import SECRET, WRONG


class AccountTest(test_http.ServerTestCase):
    def sign_up(self, username="Ada", password="pass"):
        return self.call("POST", "/accounts", {"username": username, "password": password})

    def log_in(self, username, password="pass"):
        return self.call("POST", "/login", {"username": username, "password": password})

    def restart(self):
        self.stop_server()
        self.start_server()

    def test_bad_sign_ups(self):
        for username, password in (("ab", "pass"), ("x" * 21, "pass"), ("a b", "pass"),
                                   ("Adé", "pass"), (None, "pass"), ("Ada", "abc"),
                                   ("Ada", None), ("Ada", 1234)):
            self.assertEqual(self.sign_up(username, password)[0], 400, (username, password))
        self.assertEqual(self.sign_up()[0], 201)
        self.assertEqual(self.sign_up("ADA")[0], 409)

    def test_login_and_me(self):
        _, made = self.sign_up()
        for username, password in (("Bo_", "pass"), ("Ada", "PASS"), (None, None)):
            self.assertEqual(self.log_in(username, password)[0], 401)
        status, again = self.log_in("aDA")
        self.assertEqual((status, again["playerId"], again["name"]),
                         (200, made["playerId"], "Ada"))
        self.assertNotEqual(again["token"], made["token"])
        me = {"playerId": made["playerId"], "name": "Ada", "account": True}
        for token in (made["token"], again["token"]):
            self.assertEqual(self.call("GET", "/me", token=token), (200, me))
        guest = self.call("POST", "/players", {"name": "Ada"})[1]
        self.assertFalse(self.call("GET", "/me", token=guest["token"])[1]["account"])
        self.assertEqual(self.call("GET", "/me")[0], 401)

    def test_log_out_ends_only_that_token(self):
        first = self.sign_up()[1]["token"]
        second = self.log_in("Ada")[1]["token"]
        guest = self.call("POST", "/players", {"name": "Bo"})[1]["token"]
        for token in (first, guest):
            self.assertEqual(self.call("POST", "/logout", token=token), (200, {"ok": True}))
        for token in (first, guest, "nonsense", None):
            self.assertEqual(self.call("POST", "/logout", token=token)[0], 401)
        self.restart()
        for token in (first, guest):
            self.assertEqual(self.call("GET", "/me", token=token)[0], 401)
        self.assertEqual(self.call("GET", "/me", token=second)[0], 200)
        third = self.log_in("Ada")[1]["token"]
        self.assertEqual(self.call("GET", "/me", token=third)[0], 200)

    def test_everything_survives_a_restart(self):
        host = self.sign_up(password="hunter22")[1]
        guest = self.call("POST", "/players", {"name": "Bo"})[1]
        tokens = host["token"], guest["token"]
        game = "/games/" + self.call("POST", "/games")[1]["id"]
        self.call("POST", game + "/guesses", {"guess": WRONG})
        ids = [self.call("POST", "/duels", token=tokens[0])[1]["id"] for _ in range(3)]
        duel = "/duels/" + ids[0]
        self.call("POST", duel + "/join", token=tokens[1])
        for token in tokens:
            self.call("POST", duel + "/secret", {"secret": SECRET}, token)

        def snapshot():
            return [self.call("GET", path, token=token)
                    for token in tokens
                    for path in ("/me", "/me/duels", "/lobby", duel, game)]

        for turn, code in ((None, None), (1, WRONG), (0, SECRET)):
            if code:
                status, _ = self.call("POST", duel + "/guesses", {"guess": code}, tokens[turn])
                self.assertEqual(status, 200)
            before = snapshot()
            self.restart()
            self.assertEqual(snapshot(), before)

        mine = self.call("GET", "/me/duels", token=tokens[0])[1]["duels"]
        self.assertEqual([d["id"] for d in mine], ids)
        self.assertEqual((mine[0]["status"], mine[0]["winner"]), ("finished", host["playerId"]))
        self.assertEqual(self.log_in("ada", "hunter22")[1]["playerId"], host["playerId"])

        saved = b"".join(p.read_bytes() for p in pathlib.Path(self.data_dir).iterdir())
        for secret in ("hunter22", *tokens):
            self.assertNotIn(secret.encode(), saved)
