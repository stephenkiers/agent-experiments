import json
import threading
import unittest
from http.client import HTTPConnection

from codeduel.server import create_server


class HttpTest(unittest.TestCase):
    def setUp(self):
        self.server = create_server("127.0.0.1", 0)
        threading.Thread(target=self.server.serve_forever, daemon=True).start()
        self.addCleanup(self.server.server_close)
        self.addCleanup(self.server.shutdown)

    def call(self, method, path, body=None, token=None):
        connection = HTTPConnection(*self.server.server_address, timeout=5)
        try:
            headers = {"Authorization": f"Bearer {token}"} if token else {}
            connection.request(method, path, body, headers)
            response = connection.getresponse()
            return response.status, json.loads(response.read())
        finally:
            connection.close()

    def guess(self, game_id, colours):
        return self.call("POST", f"/games/{game_id}/guesses", json.dumps({"guess": colours}))

    def new_game(self):
        status, game = self.call("POST", "/games")
        self.assertEqual(status, 201)
        with self.server.state.games.open(game["id"]) as stored:
            stored.secret = ["red"] * 4
        return game["id"]

    def test_health(self):
        self.assertEqual(self.call("GET", "/health")[0], 200)

    def test_new_game(self):
        status, game = self.call("POST", "/games", "{}")
        self.assertEqual(status, 201)
        self.assertEqual(game, {"id": game["id"], "status": "in_progress",
                                "maxGuesses": 8, "guessesLeft": 8, "guesses": []})

    def test_secret_appears_only_when_finished(self):
        for colour, turns, result in (("red", 1, "won"), ("blue", 8, "lost")):
            game_id = self.new_game()
            for turn in range(turns):
                self.assertNotIn("secret", self.call("GET", f"/games/{game_id}")[1])
                status, reply = self.guess(game_id, [colour.upper()] * 4)
                self.assertEqual(status, 200)
                self.assertEqual("secret" in reply, turn == turns - 1)
            state = self.call("GET", f"/games/{game_id}")[1]
            self.assertEqual((reply["status"], state["status"]), (result, result))
            self.assertEqual(reply["secret"], ["red"] * 4)
            self.assertEqual(state["secret"], ["red"] * 4)
            self.assertEqual(state["guesses"][0]["guess"], [colour] * 4)
            self.assertEqual(self.guess(game_id, ["red"] * 4)[0], 409)

    def test_errors(self):
        game_id = self.new_game()
        url = f"/games/{game_id}/guesses"
        for body in (None, "nonsense", "[]", "{}", '{"guess": ["red"]}', "[" * 5000):
            status, reply = self.call("POST", url, body)
            self.assertEqual((status, list(reply)), (400, ["error"]), body)
        self.assertEqual(self.call("GET", f"/games/{game_id}")[1]["guessesLeft"], 8)
        self.assertEqual(self.call("GET", "/games/nope")[0], 404)
        self.assertEqual(self.guess("nope", ["red"] * 4)[0], 404)
        self.assertEqual(self.call("DELETE", "/games")[0], 501)

    def send(self, token, method, path, data=None):
        return self.call(method, path, None if data is None else json.dumps(data), token)

    def player(self, name):
        status, player = self.send(None, "POST", "/players", {"name": name})
        self.assertEqual(status, 201)
        return player

    def test_names(self):
        for name in ("", "   ", "x" * 21, 7, None):
            self.assertEqual(self.send(None, "POST", "/players", {"name": name})[0], 400, name)
        self.assertEqual(self.player("  Sam ")["name"], "Sam")

    def test_duel(self):
        host, joiner, other = (self.player(n) for n in ("Hana", "Jo", "Sam"))
        h, j, o = host["token"], joiner["token"], other["token"]
        secret, miss = ["red", "blue", "green", "yellow"], ["purple"] * 4
        for token in (None, "nope"):
            self.assertEqual(self.send(token, "GET", "/lobby")[0], 401)
            self.assertEqual(self.send(token, "GET", "/duels/nope")[0], 401)
        self.assertEqual(self.send(h, "GET", "/duels/nope")[0], 404)

        status, duel = self.send(h, "POST", "/duels")
        self.assertEqual((status, duel["status"]), (201, "waiting"))
        url = f"/duels/{duel['id']}"
        self.assertEqual(self.send(j, "GET", "/lobby")[1], {"duels": [
            {"id": duel["id"], "host": {"playerId": host["playerId"], "name": "Hana"}}]})
        self.assertEqual(self.send(h, "POST", url + "/secret", {"secret": secret})[0], 409)
        self.assertEqual(self.send(h, "POST", url + "/join")[0], 409)
        self.assertEqual(self.send(j, "POST", url + "/join")[1]["status"], "setup")
        self.assertEqual(self.send(o, "POST", url + "/join")[0], 409)
        self.assertEqual(self.send(o, "GET", "/lobby")[1], {"duels": []})
        for method, path in (("GET", ""), ("POST", "/secret"), ("POST", "/guesses")):
            self.assertEqual(self.send(o, method, url + path)[0], 403, path)

        self.assertEqual(self.send(h, "POST", url + "/secret", {"secret": ["red"]})[0], 400)
        status, state = self.send(h, "POST", url + "/secret", {"secret": secret})
        self.assertEqual((status, state["status"]), (200, "setup"))
        self.assertNotIn("secrets", state)
        self.assertNotIn("yellow", json.dumps(state))
        self.assertEqual(self.send(h, "POST", url + "/secret")[0], 409)
        self.assertEqual(self.send(j, "POST", url + "/guesses", {"guess": miss})[0], 409)
        state = self.send(j, "POST", url + "/secret", {"secret": secret})[1]
        self.assertEqual((state["status"], state["turn"]), ("in_progress", joiner["playerId"]))
        self.assertNotIn("secrets", state)

        self.assertEqual(self.send(h, "POST", url + "/guesses", {"guess": miss})[0], 409)
        self.assertEqual(self.send(j, "POST", url + "/guesses", {"guess": ["pink"] * 4})[0], 400)
        self.assertEqual(self.send(j, "POST", url + "/guesses", {"guess": secret})[1], {
            "feedback": {"exact": 4, "partial": 0}, "status": "in_progress",
            "turn": host["playerId"], "guessesLeft": 7})
        self.assertNotIn("secrets", self.send(h, "GET", url)[1])
        self.assertEqual(self.send(h, "POST", url + "/guesses", {"guess": miss})[1]["status"],
                         "finished")
        state = self.send(h, "GET", url)[1]
        self.assertEqual((state["winner"], state["draw"], state["turn"], state["maxGuesses"]),
                         (joiner["playerId"], False, None, 8))
        self.assertEqual(state["secrets"],
                         {host["playerId"]: secret, joiner["playerId"]: secret})
        self.assertEqual(state["players"][0]["playerId"], host["playerId"])
        self.assertEqual(self.send(j, "POST", url + "/guesses")[0], 409)
