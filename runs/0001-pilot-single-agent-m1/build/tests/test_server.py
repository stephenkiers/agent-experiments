import json
import threading
import unittest
from http.client import HTTPConnection

from codeduel.game import GameStore
from codeduel.server import Handler, create_server

SECRET = ["red", "red", "blue", "green"]
WRONG = {"guess": ["orange"] * 4}


class ServerTest(unittest.TestCase):
    def setUp(self):
        Handler.log_message = lambda *args: None
        store = GameStore(make_secret=lambda: SECRET)
        self.server = create_server(("127.0.0.1", 0), store)
        threading.Thread(target=self.server.serve_forever, args=(0.01,), daemon=True).start()
        self.addCleanup(self.server.server_close)
        self.addCleanup(self.server.shutdown)

    def call(self, method, path, body=None):
        connection = HTTPConnection("127.0.0.1", self.server.server_port, timeout=5)
        self.addCleanup(connection.close)
        if body is not None and not isinstance(body, str):
            body = json.dumps(body)
        connection.request(method, path, body)
        response = connection.getresponse()
        return response.status, json.loads(response.read())

    def new_game(self):
        status, game = self.call("POST", "/games")
        self.assertEqual(status, 201)
        return game

    def test_health_and_new_game(self):
        self.assertEqual(self.call("GET", "/health")[0], 200)
        game = self.new_game()
        self.assertEqual(
            game,
            {"id": game["id"], "status": "in_progress", "maxGuesses": 8,
             "guessesLeft": 8, "guesses": []},
        )
        self.assertEqual(self.call("POST", "/games", {})[0], 201)

    def test_win(self):
        url = f"/games/{self.new_game()['id']}"
        status, result = self.call("POST", url + "/guesses", {"guess": [c.upper() for c in SECRET]})
        self.assertEqual(status, 200)
        self.assertEqual(result, {"feedback": {"exact": 4, "partial": 0}, "status": "won",
                                  "guessesLeft": 7, "secret": SECRET})
        state = self.call("GET", url)[1]
        self.assertEqual(state["secret"], SECRET)
        self.assertEqual(state["guesses"][0]["guess"], SECRET)
        self.assertEqual(self.call("POST", url + "/guesses", WRONG)[0], 409)

    def test_lose_after_eight_guesses_and_hide_secret_until_then(self):
        url = f"/games/{self.new_game()['id']}"
        for left in range(7, 0, -1):
            result = self.call("POST", url + "/guesses", WRONG)[1]
            self.assertEqual((result["status"], result["guessesLeft"]), ("in_progress", left))
            self.assertNotIn("secret", result)
            self.assertNotIn("secret", self.call("GET", url)[1])
        result = self.call("POST", url + "/guesses", WRONG)[1]
        self.assertEqual((result["status"], result["secret"]), ("lost", SECRET))
        self.assertEqual(self.call("GET", url)[1]["secret"], SECRET)
        self.assertEqual(self.call("POST", url + "/guesses", WRONG)[0], 409)

    def test_errors_do_not_use_a_turn(self):
        url = f"/games/{self.new_game()['id']}"
        for body in ("", "nonsense", "[]", "{}", "[" * 5000, {"guess": ["pink"] * 4}):
            status, error = self.call("POST", url + "/guesses", body)
            self.assertEqual(status, 400)
            self.assertIn("error", error)
        self.assertEqual(self.call("GET", url)[1]["guessesLeft"], 8)

    def test_unknown_game_and_route(self):
        self.assertEqual(self.call("GET", "/games/nope")[0], 404)
        self.assertEqual(self.call("POST", "/games/nope/guesses", "nonsense")[0], 404)
        self.assertEqual(self.call("GET", "/nope")[0], 404)
        self.assertEqual(self.call("PUT", "/games")[0], 501)
