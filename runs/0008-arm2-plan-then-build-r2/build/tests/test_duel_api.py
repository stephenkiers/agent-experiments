import json
import unittest

from codeduel import api
from codeduel.store import Stores

HOST_CODE = ["red", "red", "blue", "blue"]
JOINER_CODE = ["green", "green", "yellow", "yellow"]
MISS = ["purple"] * 4


class DuelApiTests(unittest.TestCase):
    def setUp(self):
        self.stores = Stores()
        self.host = self.register("Hana")
        self.joiner = self.register("Jo")
        self.other = self.register("Ola")
        self.responses = []  # everything sent after registration

    def register(self, name):
        code, player = api.handle(
            self.stores, "POST", "/players", json.dumps({"name": name}).encode())
        self.assertEqual(code, 201)
        self.assertEqual(sorted(player), ["name", "playerId", "token"])
        return player

    def call(self, player, method, path, data=None, body=None):
        if body is None:
            body = b"" if data is None else json.dumps(data).encode()
        header = f"Bearer {player['token']}" if player else None
        response = api.handle(self.stores, method, path, body, header)
        self.responses.append(response[1])
        return response

    def assertError(self, response, code):
        self.assertEqual(response[0], code, response)
        self.assertEqual(list(response[1]), ["error"])

    def open_duel(self):
        code, duel = self.call(self.host, "POST", "/duels")
        self.assertEqual(code, 201)
        return f"/duels/{duel['id']}"

    def start_duel(self):
        url = self.open_duel()
        self.assertEqual(self.call(self.joiner, "POST", url + "/join")[0], 200)
        for player, secret in ((self.host, HOST_CODE), (self.joiner, JOINER_CODE)):
            code, duel = self.call(player, "POST", url + "/secret", {"secret": secret})
            self.assertEqual(code, 200)
        self.assertEqual(duel["status"], "in_progress")
        return url

    def guess(self, player, url, guess):
        return self.call(player, "POST", url + "/guesses", {"guess": guess})

    def test_names(self):
        for data in ({}, {"name": ""}, {"name": "  "}, {"name": "a" * 21}, {"name": 3}):
            self.assertError(self.call(None, "POST", "/players", data), 400)
        self.assertError(self.call(None, "POST", "/players", body=b"["), 400)
        self.assertEqual(self.register(" Jo ")["name"], "Jo")

    def test_new_duel_and_lobby(self):
        url = self.open_duel()
        duel_id = url.rsplit("/", 1)[1]
        self.assertEqual(self.call(self.host, "GET", url), (200, {
            "id": duel_id, "status": "waiting",
            "players": [{"playerId": self.host["playerId"], "name": "Hana",
                         "secretSet": False, "guesses": []}],
            "turn": None, "winner": None, "draw": False, "maxGuesses": 8,
        }))
        self.assertEqual(self.call(self.joiner, "GET", "/lobby"), (200, {"duels": [
            {"id": duel_id,
             "host": {"playerId": self.host["playerId"], "name": "Hana"}},
        ]}))
        code, duel = self.call(self.joiner, "POST", url + "/join", {})
        self.assertEqual((code, duel["status"]), (200, "setup"))
        self.assertEqual([p["name"] for p in duel["players"]], ["Hana", "Jo"])
        self.assertEqual(self.call(self.other, "GET", "/lobby"), (200, {"duels": []}))

    def test_whole_duel_hides_secrets_until_finished(self):
        url = self.start_duel()
        self.assertEqual(self.guess(self.joiner, url, HOST_CODE), (200, {
            "feedback": {"exact": 4, "partial": 0}, "status": "in_progress",
            "turn": self.host["playerId"], "guessesLeft": 7,
        }))
        self.call(self.joiner, "GET", url)
        for response in self.responses:
            self.assertNotIn("secrets", response)
        code, result = self.guess(self.host, url, MISS)
        self.assertEqual((result["status"], result["turn"]), ("finished", None))
        duel = self.call(self.host, "GET", url)[1]
        self.assertEqual(duel["winner"], self.joiner["playerId"])
        self.assertEqual(duel["secrets"], {
            self.host["playerId"]: HOST_CODE, self.joiner["playerId"]: JOINER_CODE})
        sent = json.dumps(self.responses)
        for player in (self.host, self.joiner):
            self.assertNotIn(player["token"], sent)

    def test_drawn_duel(self):
        url = self.start_duel()
        for _ in range(8):
            self.guess(self.joiner, url, MISS)
            code, result = self.guess(self.host, url, MISS)
            self.assertEqual(code, 200)
        self.assertEqual((result["status"], result["guessesLeft"]), ("finished", 0))
        self.assertTrue(self.call(self.host, "GET", url)[1]["draw"])

    def test_two_duels_side_by_side(self):
        first, second = self.start_duel(), self.start_duel()
        self.guess(self.joiner, first, MISS)
        duel = self.call(self.joiner, "GET", second)[1]
        self.assertEqual(duel["turn"], self.joiner["playerId"])
        self.assertEqual(duel["players"][1]["guesses"], [])

    def test_unauthorised(self):
        url = self.open_duel()
        routes = [("POST", "/duels"), ("GET", "/lobby"), ("GET", url),
                  ("POST", url + "/join"), ("POST", url + "/secret"),
                  ("POST", url + "/guesses"), ("GET", "/duels/nope")]
        headers = [None, "", "Bearer", "Bearer nope", "Basic " + self.host["token"],
                   self.host["token"], "Bearer a b"]
        for method, path in routes:
            for header in headers:
                with self.subTest(path=path, header=header):
                    self.assertError(
                        api.handle(self.stores, method, path, b"{", header), 401)
        self.assertEqual(api.handle(
            self.stores, "GET", url, b"", "bearer " + self.host["token"])[0], 200)

    def test_check_order(self):
        url = self.open_duel()
        self.assertError(self.call(None, "GET", "/duels/x/y"), 404)
        self.assertError(self.call(None, "GET", "/players"), 405)
        self.assertError(self.call(None, "GET", url + "/join"), 405)
        for suffix in ("", "/join", "/secret", "/guesses"):
            method = "GET" if not suffix else "POST"
            self.assertError(
                self.call(self.host, method, "/duels/nope" + suffix, body=b"{"), 404)
        self.assertError(self.call(self.other, "GET", url), 403)
        self.assertError(self.call(self.other, "POST", url + "/secret", body=b"{"), 403)
        self.assertError(self.call(self.other, "POST", url + "/guesses", body=b"{"), 403)
        self.assertError(self.call(self.host, "POST", url + "/join", body=b"{"), 400)
        self.assertError(self.call(self.host, "POST", url + "/join"), 409)
        self.assertError(self.call(self.host, "POST", url + "/secret", body=b"{"), 400)
        self.assertError(self.call(self.host, "POST", url + "/secret", {}), 409)
        self.assertError(self.guess(self.host, url, []), 409)
        self.call(self.joiner, "POST", url + "/join")
        self.assertError(self.call(self.other, "POST", url + "/join"), 409)
        self.assertError(self.call(self.host, "POST", url + "/secret", {}), 400)
        self.call(self.host, "POST", url + "/secret", {"secret": HOST_CODE})
        self.assertError(self.call(self.host, "POST", url + "/secret", {}), 409)
        self.call(self.joiner, "POST", url + "/secret", {"secret": JOINER_CODE})
        self.assertError(self.guess(self.host, url, []), 409)
        self.assertError(self.guess(self.joiner, url, []), 400)
        self.assertError(self.call(self.joiner, "POST", url + "/guesses", body=b""), 400)


if __name__ == "__main__":
    unittest.main()
