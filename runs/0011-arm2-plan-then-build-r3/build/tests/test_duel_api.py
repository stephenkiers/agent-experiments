import json
import threading
import unittest

from codeduel import api
from codeduel.state import AppState

HOST_SECRET = ["red", "red", "blue", "blue"]
GUEST_SECRET = ["green", "green", "yellow", "yellow"]
MISS = ["orange"] * 4


def body(**fields):
    return json.dumps(fields).encode()


class DuelApiTest(unittest.TestCase):
    def setUp(self):
        self.state = AppState()
        self.responses = []
        self.host, self.guest, self.other = map(self.player, ("Hal", "Gus", "Oz"))

    def call(self, player, method, path, data=b""):
        auth = player and f"Bearer {player['token']}"
        result = api.handle(self.state, method, path, data, auth)
        self.responses.append(result[1])
        return result

    def player(self, name):
        status, player = self.call(None, "POST", "/players", body(name=name))
        self.assertEqual(status, 201)
        self.assertEqual(sorted(player), ["name", "playerId", "token"])
        return player

    def open_duel(self):
        status, duel = self.call(self.host, "POST", "/duels")
        self.assertEqual((status, duel["status"]), (201, "waiting"))
        return f"/duels/{duel['id']}"

    def secret(self, player, path, code):
        return self.call(player, "POST", path + "/secret", body(secret=code))

    def guess(self, player, path, code):
        return self.call(player, "POST", path + "/guesses", body(guess=code))

    def start(self):
        path = self.open_duel()
        self.call(self.guest, "POST", path + "/join")
        self.secret(self.host, path, HOST_SECRET)
        self.secret(self.guest, path, GUEST_SECRET)
        return path

    def lobby(self):
        status, result = self.call(self.other, "GET", "/lobby")
        self.assertEqual(status, 200)
        return [f"/duels/{duel['id']}" for duel in result["duels"]]

    def test_bad_names(self):
        for data in (b"", b"nope", b"[]", b"{}", body(name=""), body(name=3),
                     body(name="x" * 21)):
            with self.subTest(data=data):
                status, result = self.call(None, "POST", "/players", data)
                self.assertEqual((status, list(result)), (400, ["error"]))

    def test_authentication(self):
        routes = [("POST", "/duels"), ("GET", "/lobby"), ("GET", "/duels/nope"),
                  ("POST", "/duels/nope/join"), ("POST", "/duels/nope/secret"),
                  ("POST", "/duels/nope/guesses")]
        token = self.host["token"]
        for header in (None, "", token, "Bearer", "Bearer nope", f"Basic {token}",
                       f"Bearer {token} x", f"Bearer {self.host['playerId']}"):
            for method, path in routes:
                with self.subTest(header=header, path=path):
                    result = api.handle(self.state, method, path, b"bad", header)
                    self.assertEqual(result[0], 401)
        self.assertEqual(
            api.handle(self.state, "GET", "/lobby", b"", f"bEARER {token}")[0], 200)

    def test_unknown_duel_and_wrong_method(self):
        for method, suffix in [("GET", ""), ("POST", "/join"), ("POST", "/secret"),
                               ("POST", "/guesses")]:
            with self.subTest(suffix=suffix):
                result = self.call(self.host, method, "/duels/nope" + suffix, b"bad")
                self.assertEqual(result[0], 404)
        self.assertEqual(self.call(None, "GET", "/duels")[0], 405)
        self.assertEqual(self.call(None, "GET", "/players")[0], 405)

    def test_lobby_and_join(self):
        first, second = self.open_duel(), self.open_duel()
        self.assertEqual(self.lobby(), [first, second])
        self.assertEqual(self.call(self.host, "POST", first + "/join")[0], 409)
        status, duel = self.call(self.guest, "POST", first + "/join", b"ignored")
        self.assertEqual((status, duel["status"]), (200, "setup"))
        self.assertEqual([p["name"] for p in duel["players"]], ["Hal", "Gus"])
        self.assertEqual(self.lobby(), [second])
        for player in (self.guest, self.other, self.host):
            self.assertEqual(self.call(player, "POST", first + "/join")[0], 409)

    def test_check_order(self):
        path = self.open_duel()
        for method, suffix in [("GET", ""), ("POST", "/secret"), ("POST", "/guesses")]:
            with self.subTest(suffix=suffix):
                result = self.call(self.other, method, path + suffix, b"bad")
                self.assertEqual(result[0], 403)
        self.assertEqual(self.call(self.host, "POST", path + "/secret", b"bad")[0], 409)
        self.assertEqual(self.call(self.host, "POST", path + "/guesses", b"bad")[0], 409)
        self.call(self.guest, "POST", path + "/join")
        for data in (b"", b"bad", b"{}", body(secret=["red"])):
            self.assertEqual(self.call(self.host, "POST", path + "/secret", data)[0], 400)
        self.secret(self.host, path, HOST_SECRET)
        self.assertEqual(self.call(self.host, "POST", path + "/secret", b"bad")[0], 409)
        self.secret(self.guest, path, GUEST_SECRET)
        self.assertEqual(self.call(self.host, "POST", path + "/guesses", b"bad")[0], 409)
        for data in (b"", b"bad", b"{}", body(guess=["pink"] * 4)):
            self.assertEqual(self.call(self.guest, "POST", path + "/guesses", data)[0], 400)

    def test_whole_duel_hides_secrets_until_the_end(self):
        self.responses.clear()
        path = self.start()
        for player in (self.host, self.guest):
            self.call(player, "GET", path)
        status, result = self.guess(self.guest, path, [c.upper() for c in MISS])
        self.assertEqual((status, result), (200, {
            "feedback": {"exact": 0, "partial": 0}, "status": "in_progress",
            "turn": self.host["playerId"], "guessesLeft": 7,
        }))
        self.guess(self.host, path, MISS)
        self.call(self.host, "GET", path)
        text = json.dumps(self.responses)
        self.assertNotIn('"secrets"', text)
        for code in (HOST_SECRET, GUEST_SECRET):
            self.assertNotIn(json.dumps(code), text)

        self.guess(self.guest, path, MISS)
        result = self.guess(self.host, path, GUEST_SECRET)[1]
        self.assertEqual((result["status"], result["turn"], result["guessesLeft"]),
                         ("finished", None, 6))
        status, duel = self.call(self.guest, "GET", path)
        ids = self.host["playerId"], self.guest["playerId"]
        self.assertEqual((duel["winner"], duel["draw"], duel["turn"], duel["maxGuesses"]),
                         (ids[0], False, None, 8))
        self.assertEqual(duel["secrets"], {ids[0]: HOST_SECRET, ids[1]: GUEST_SECRET})
        self.assertEqual(duel["players"][0]["guesses"][1], {
            "guess": GUEST_SECRET, "feedback": {"exact": 4, "partial": 0},
        })
        self.assertEqual(self.guess(self.guest, path, MISS)[0], 409)

    def test_duels_are_independent(self):
        first, second = self.start(), self.start()
        self.guess(self.guest, first, HOST_SECRET)
        duel = self.call(self.host, "GET", second)[1]
        self.assertEqual(duel["turn"], self.guest["playerId"])
        self.assertEqual([p["guesses"] for p in duel["players"]], [[], []])

    def race(self, action):
        statuses = []
        threads = [threading.Thread(target=lambda i=i: statuses.append(action(i)[0]))
                   for i in range(20)]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join()
        self.assertEqual(sorted(statuses), [200] + [409] * 19)

    def test_racing_joins(self):
        path = self.open_duel()
        players = [self.player(f"p{i}") for i in range(20)]
        self.race(lambda i: self.call(players[i], "POST", path + "/join"))

    def test_racing_guesses(self):
        path = self.start()
        self.race(lambda i: self.guess(self.guest, path, MISS))
