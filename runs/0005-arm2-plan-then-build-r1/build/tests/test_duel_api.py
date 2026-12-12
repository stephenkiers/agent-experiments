import json
import unittest

from codeduel.api import Api
from codeduel.store import GameStore

ANN_SECRET = ["red", "red", "blue", "blue"]
BEN_SECRET = ["green", "green", "yellow", "yellow"]
MISS = ["orange", "purple", "orange", "purple"]


def body(**fields):
    return json.dumps(fields).encode()


class DuelApiTest(unittest.TestCase):
    def setUp(self):
        self.api = Api(GameStore())
        self.replies = []
        self.ann, self.ben, self.cat = (self.register(n) for n in ("Ann", "Ben", "Cat"))

    def register(self, name):
        status, reply = self.api.handle("POST", "/players", body(name=name))
        self.assertEqual((status, reply["name"]), (201, name))
        return reply

    def call(self, player, method, path, raw=b""):
        status, reply = self.api.handle(method, path, raw, "Bearer " + player["token"])
        self.replies.append(reply)
        return status, reply

    def open(self):
        status, state = self.call(self.ann, "POST", "/duels")
        self.assertEqual((status, state["status"]), (201, "waiting"))
        return "/duels/" + state["id"]

    def secret(self, player, path, code):
        return self.call(player, "POST", path + "/secret", body(secret=code))

    def guess(self, player, path, code):
        return self.call(player, "POST", path + "/guesses", body(guess=code))

    def start(self):
        path = self.open()
        self.assertEqual(self.call(self.ben, "POST", path + "/join")[1]["status"], "setup")
        self.assertEqual(self.secret(self.ann, path, ANN_SECRET)[1]["status"], "setup")
        status, state = self.secret(self.ben, path, BEN_SECRET)
        self.assertEqual((status, state["status"], state["turn"]),
                         (200, "in_progress", self.ben["playerId"]))
        return path

    def assert_no_secret(self):
        for reply in self.replies:
            text = json.dumps(reply)
            self.assertNotIn('"secrets"', text)
            for code in (ANN_SECRET, BEN_SECRET):
                self.assertNotIn(json.dumps(code), text)
            for key in ("token",):
                self.assertNotIn(key, reply)

    def test_bad_names(self):
        for raw in (b"", b"junk", b"[]", b"{}", body(name=""), body(name="  "),
                    body(name=None), body(name="a" * 21)):
            with self.subTest(raw=raw):
                status, reply = self.api.handle("POST", "/players", raw)
                self.assertEqual((status, list(reply)), (400, ["error"]))

    def test_every_duel_route_needs_a_token(self):
        routes = (("POST", "/duels"), ("GET", "/lobby"), ("GET", "/duels/x"),
                  ("POST", "/duels/x/join"), ("POST", "/duels/x/secret"),
                  ("POST", "/duels/x/guesses"))
        token = self.ann["token"]
        for method, path in routes:
            for header in (None, "", "Bearer", "Bearer nope", token, "Basic " + token):
                with self.subTest(path=path, header=header):
                    self.assertEqual(self.api.handle(method, path, b"", header)[0], 401)
        self.assertEqual(self.api.handle("GET", "/lobby", b"", "bearer " + token)[0], 200)
        self.assertEqual(self.api.handle("GET", "/duels", b"")[0], 404)

    def test_lobby(self):
        path = self.open()
        entry = {"id": path.rsplit("/", 1)[1],
                 "host": {"playerId": self.ann["playerId"], "name": "Ann"}}
        self.assertEqual(self.call(self.ben, "GET", "/lobby"), (200, {"duels": [entry]}))
        self.call(self.ben, "POST", path + "/join")
        self.assertEqual(self.call(self.cat, "GET", "/lobby"), (200, {"duels": []}))

    def test_unknown_outsider_and_join_conflicts(self):
        for suffix in ("join", "secret", "guesses"):
            self.assertEqual(self.call(self.ann, "POST", "/duels/x/" + suffix, b"junk")[0], 404)
        self.assertEqual(self.call(self.ann, "GET", "/duels/x")[0], 404)
        path = self.open()
        self.assertEqual(self.call(self.ann, "POST", path + "/join")[0], 409)
        self.assertEqual(self.call(self.ben, "GET", path)[0], 403)
        self.call(self.ben, "POST", path + "/join")
        for player in (self.ben, self.cat):
            self.assertEqual(self.call(player, "POST", path + "/join")[0], 409)
        self.assertEqual(self.call(self.cat, "GET", path)[0], 403)
        self.assertEqual(self.secret(self.cat, path, ["x"])[0], 403)
        self.assertEqual(self.guess(self.cat, path, ["x"])[0], 403)

    def test_conflicts_come_before_bad_bodies(self):
        path = self.open()
        self.assertEqual(self.call(self.ann, "POST", path + "/secret", b"junk")[0], 409)
        self.assertEqual(self.call(self.ann, "POST", path + "/guesses", b"junk")[0], 409)
        self.call(self.ben, "POST", path + "/join")
        for raw in (b"junk", b"{}", body(secret=["red"])):
            self.assertEqual(self.call(self.ann, "POST", path + "/secret", raw)[0], 400)
        self.secret(self.ann, path, ANN_SECRET)
        self.assertEqual(self.call(self.ann, "POST", path + "/secret", b"junk")[0], 409)
        self.secret(self.ben, path, BEN_SECRET)
        self.assertEqual(self.call(self.ann, "POST", path + "/guesses", b"junk")[0], 409)
        for raw in (b"junk", b"{}", body(guess=["red"])):
            self.assertEqual(self.call(self.ben, "POST", path + "/guesses", raw)[0], 400)

    def test_whole_duel_won(self):
        path = self.start()
        status, reply = self.guess(self.ben, path, MISS)
        self.assertEqual((status, reply), (200, {
            "feedback": {"exact": 0, "partial": 0}, "status": "in_progress",
            "turn": self.ann["playerId"], "guessesLeft": 7}))
        state = self.call(self.ben, "GET", path)[1]
        self.assertEqual([p["name"] for p in state["players"]], ["Ann", "Ben"])
        self.assertEqual([p["secretSet"] for p in state["players"]], [True, True])
        self.assertEqual(state["players"][1]["guesses"],
                         [{"guess": MISS, "feedback": {"exact": 0, "partial": 0}}])
        self.guess(self.ann, path, MISS)
        self.assert_no_secret()
        # The cracking guess is shown to the two players, as the plan decides.
        self.assertEqual(self.guess(self.ben, path, ANN_SECRET)[1]["status"], "in_progress")
        state = self.call(self.ann, "GET", path)[1]
        self.assertNotIn("secrets", state)
        self.assertNotIn(json.dumps(BEN_SECRET), json.dumps(state))
        self.assertEqual(self.guess(self.ann, path, MISS)[1]["status"], "finished")
        state = self.call(self.ann, "GET", path)[1]
        self.assertEqual((state["winner"], state["draw"], state["turn"]),
                         (self.ben["playerId"], False, None))
        self.assertEqual(state["secrets"], {self.ann["playerId"]: ANN_SECRET,
                                            self.ben["playerId"]: BEN_SECRET})
        self.assertEqual(self.guess(self.ben, path, MISS)[0], 409)

    def test_whole_duel_drawn(self):
        path = self.start()
        for _ in range(8):
            self.assert_no_secret()
            self.guess(self.ben, path, MISS)
            reply = self.guess(self.ann, path, MISS)[1]
        self.assertEqual((reply["status"], reply["turn"], reply["guessesLeft"]),
                         ("finished", None, 0))
        state = self.call(self.ben, "GET", path)[1]
        self.assertEqual((state["winner"], state["draw"]), (None, True))
        self.assertIn("secrets", state)
