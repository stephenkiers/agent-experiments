"""Checks the contract over real HTTP."""

import http.client
import json
import tempfile
import threading
import unittest

from codeduel import rules
from codeduel.api import App
from codeduel.server import Handler, Server

SECRET = ["red", "blue", "green", "yellow"]
WRONG = ["purple"] * 4
HARD_SECRET = ["pink", "white", "red", "blue", "pink"]


class ServerTestCase(unittest.TestCase):
    """A fresh server for each test. Holds no tests of its own."""

    def setUp(self):
        Handler.log_message = lambda *args: None
        data = tempfile.TemporaryDirectory()
        self.addCleanup(data.cleanup)
        self.data_dir = data.name
        self.start_server()
        self.addCleanup(lambda: self.stop_server())

    def start_server(self):
        app = App(self.data_dir, lambda mode: SECRET if mode == rules.NORMAL else HARD_SECRET)
        self.server = Server(("127.0.0.1", 0), app)
        threading.Thread(target=self.server.serve_forever, daemon=True).start()

    def stop_server(self):
        self.server.shutdown()
        self.server.server_close()
        self.server.app.database.close()

    def call(self, method, path, body=None, token=None):
        connection = http.client.HTTPConnection(*self.server.server_address, timeout=5)
        self.addCleanup(connection.close)
        if body is not None and not isinstance(body, str):
            body = json.dumps(body)
        headers = {"Authorization": "Bearer " + token} if token else {}
        connection.request(method, path, body, headers)
        response = connection.getresponse()
        return response.status, json.loads(response.read())

class HttpTest(ServerTestCase):
    def new_game(self):
        status, game = self.call("POST", "/games")
        self.assertEqual(status, 201)
        return "/games/" + game["id"]

    def guess(self, game, colours):
        return self.call("POST", game + "/guesses", {"guess": colours})

    def test_health_and_new_game(self):
        self.assertEqual(self.call("GET", "/health")[0], 200)
        status, game = self.call("POST", "/games", {})
        self.assertEqual(status, 201)
        del game["id"]
        self.assertEqual(game, {"status": "in_progress", "difficulty": "normal",
                                "maxGuesses": 8,
                                "guessesLeft": 8, "guesses": [], "hints": [], "owner": None})

    def test_winning_reveals_secret_and_ends_game(self):
        game = self.new_game()
        status, result = self.guess(game, [c.upper() for c in SECRET])
        self.assertEqual(status, 200)
        self.assertEqual(result, {"feedback": {"exact": 4, "partial": 0},
                                  "status": "won", "guessesLeft": 7, "secret": SECRET})
        state = self.call("GET", game)[1]
        self.assertEqual(state["secret"], SECRET)
        self.assertEqual(state["guesses"][0]["guess"], SECRET)
        self.assertEqual(self.guess(game, SECRET)[0], 409)

    def test_losing_after_eight_guesses(self):
        game = self.new_game()
        for left in range(7, 0, -1):
            result = self.guess(game, WRONG)[1]
            self.assertEqual((result["status"], result["guessesLeft"]), ("in_progress", left))
            self.assertNotIn("secret", result)
        self.assertNotIn("secret", self.call("GET", game)[1])
        result = self.guess(game, WRONG)[1]
        self.assertEqual((result["status"], result["secret"]), ("lost", SECRET))
        self.assertEqual(self.call("GET", game)[1]["secret"], SECRET)
        self.assertEqual(self.guess(game, WRONG)[0], 409)

    def test_invalid_guess_keeps_the_turn(self):
        game = self.new_game()
        for body in ("", "nonsense", "[]", "{}", {"guess": ["red"]}, "[" * 5000):
            status, result = self.call("POST", game + "/guesses", body)
            self.assertEqual(status, 400)
            self.assertIn("error", result)
        self.assertEqual(self.call("GET", game)[1]["guessesLeft"], 8)

    def test_errors_are_json(self):
        self.assertEqual(self.call("GET", "/games/nope")[0], 404)
        self.assertEqual(self.guess("/games/nope", WRONG)[0], 404)
        self.assertEqual(self.call("GET", "/nowhere")[0], 404)
        self.assertEqual(self.call("DELETE", "/games")[0], 501)
        self.assertEqual(self.call("POST", "/games", "x" * 20_000)[0], 400)
