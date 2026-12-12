import json
import tempfile
import unittest

from codeduel import api

SECRET = ["red", "red", "red", "red"]


class DeleteAccountTest(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.folder = folder.name
        self.start()
        self.ann = self.account("Ann")
        self.ben = self.account("Ben")

    def start(self):
        self.app = api.App(self.folder)
        self.addCleanup(self.app.database.close)

    def call(self, method, path, who=None, **body):
        header = f"Bearer {who['token']}" if who else None
        return api.handle(self.app, method, path, json.dumps(body).encode(), header)

    def account(self, name):
        return self.call("POST", "/accounts", username=name, password="pass1")[1]

    def duel(self, host, joiner=None):
        path = "/duels/" + self.call("POST", "/duels", host)[1]["id"]
        if joiner:
            self.call("POST", f"{path}/join", joiner)
        return path

    def delete(self, who, password="pass1"):
        return self.call("POST", "/me/delete", who, password=password)[0]

    def test_refusals_change_nothing(self):
        guest = self.call("POST", "/players", name="Gus")[1]
        self.assertEqual(self.delete(None), 401)
        self.assertEqual(self.delete(guest), 409)
        for password in ("wrong", None, 5):
            self.assertEqual(self.delete(self.ann, password), 403)
        self.assertEqual(self.call("GET", "/me", self.ann)[0], 200)

    def test_delete_and_restart(self):
        waiting = self.duel(self.ann)
        setup = self.duel(self.ben, self.ann)
        done = self.duel(self.ann, self.ben)
        self.call("POST", f"{done}/forfeit", self.ben)
        login = {"username": "ann", "password": "pass1"}
        second = self.call("POST", "/login", **login)[1]
        game = self.call("POST", "/games", self.ann)[1]["id"]

        self.assertEqual(self.delete(self.ann), 200)
        for _ in range(2):
            for token in (self.ann, second):
                self.assertEqual(self.call("GET", "/me", token)[0], 401)
            self.assertEqual(self.call("POST", "/login", **login)[0], 401)
            self.assertEqual(self.call("GET", waiting, self.ben)[0], 404)
            self.assertEqual(self.call("GET", f"/games/{game}")[0], 404)
            self.assertEqual(self.call("GET", "/lobby", self.ben)[1], {"duels": []})
            forfeited = self.call("GET", setup, self.ben)[1]
            self.assertEqual(forfeited["winner"], self.ben["playerId"])
            self.assertEqual(forfeited["forfeitedBy"], self.ann["playerId"])
            for path in (setup, done):
                players = self.call("GET", path, self.ben)[1]["players"]
                self.assertIn(
                    (self.ann["playerId"], "deleted player"),
                    [(p["playerId"], p["name"]) for p in players],
                )
                self.assertEqual(
                    self.call("POST", f"{path}/rematch", self.ben)[0], 409
                )
            stats = f"/players/{self.ann['playerId']}/stats"
            self.assertEqual(self.call("GET", stats, self.ben)[0], 404)
            stats = f"/players/{self.ben['playerId']}/stats"
            self.assertEqual(self.call("GET", stats, self.ben)[1]["played"], 2)
            leaders = self.call("GET", "/leaderboard")[1]["leaders"]
            self.assertEqual([each["name"] for each in leaders], ["Ben"])
            self.start()
        self.assertNotEqual(self.account("Ann")["playerId"], self.ann["playerId"])
