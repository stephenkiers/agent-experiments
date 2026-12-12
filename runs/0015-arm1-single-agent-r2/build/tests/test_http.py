import json
import tempfile
import threading
import unittest
from http.client import HTTPConnection

from codeduel.server import Handler, create_server

SECRET = ("red", "blue", "green", "yellow")
WRONG = ["purple"] * 4


class HttpTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        Handler.log_message = lambda *args: None
        data = tempfile.TemporaryDirectory()
        cls.addClassCleanup(data.cleanup)
        cls.server = create_server("127.0.0.1", 0, data.name, lambda difficulty: SECRET)
        threading.Thread(target=cls.server.serve_forever, daemon=True).start()

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()

    def request(self, method, path, body=None):
        connection = HTTPConnection("127.0.0.1", self.server.server_port, timeout=5)
        self.addCleanup(connection.close)
        connection.request(method, path, body)
        response = connection.getresponse()
        return response.status, json.loads(response.read())

    def new_game(self):
        status, game = self.request("POST", "/games")
        self.assertEqual(status, 201)
        return "/games/" + game["id"]

    def guess(self, game, colours):
        return self.request("POST", game + "/guesses", json.dumps({"guess": colours}))

    def test_health(self):
        self.assertEqual(self.request("GET", "/health")[0], 200)

    def test_new_game(self):
        status, game = self.request("POST", "/games", "{}")
        self.assertEqual(status, 201)
        self.assertEqual(
            game, {"id": game["id"], "owner": None, "status": "in_progress", "difficulty": "normal",
                   "maxGuesses": 8,
                   "guessesLeft": 8, "guesses": [], "hints": []})

    def test_win(self):
        game = self.new_game()
        status, result = self.guess(game, ["Red", "BLUE", "green", "yellow"])
        self.assertEqual(status, 200)
        self.assertEqual(result, {"feedback": {"exact": 4, "partial": 0},
                                  "status": "won", "guessesLeft": 7,
                                  "secret": list(SECRET)})
        state = self.request("GET", game)[1]
        self.assertEqual(state["secret"], list(SECRET))
        self.assertEqual(state["guesses"][0]["guess"], list(SECRET))
        self.assertEqual(self.guess(game, WRONG)[0], 409)

    def test_lose_after_eight_guesses(self):
        game = self.new_game()
        for left in range(7, 0, -1):
            result = self.guess(game, WRONG)[1]
            self.assertEqual((result["status"], result["guessesLeft"]),
                             ("in_progress", left))
            self.assertNotIn("secret", result)
        self.assertNotIn("secret", self.request("GET", game)[1])
        result = self.guess(game, WRONG)[1]
        self.assertEqual((result["status"], result["guessesLeft"]), ("lost", 0))
        self.assertEqual(result["secret"], list(SECRET))
        self.assertEqual(self.request("GET", game)[1]["secret"], list(SECRET))
        self.assertEqual(self.guess(game, WRONG)[0], 409)

    def test_invalid_guess_keeps_the_turn(self):
        game = self.new_game()
        for body in (None, "", "nonsense", "[]", "{}", '{"guess": ["red"]}',
                     "[" * 5000, "x" * 20000):
            with self.subTest(body=body and body[:20]):
                status, result = self.request("POST", game + "/guesses", body)
                self.assertEqual(status, 400)
                self.assertIn("error", result)
        self.assertEqual(self.request("GET", game)[1]["guessesLeft"], 8)

    def test_hints(self):
        game = self.new_game()
        hints = [{"position": 0, "colour": "red"}, {"position": 1, "colour": "blue"}]
        for hint, left in zip(hints, (7, 6)):
            self.assertEqual(
                self.request("POST", game + "/hint"),
                (200, {**hint, "guessesLeft": left, "status": "in_progress"}))
        self.assertEqual(self.request("POST", game + "/hint")[0], 409)
        state = self.request("GET", game)[1]
        self.assertEqual(
            (state["hints"], state["guesses"], state["guessesLeft"]), (hints, [], 6))
        self.assertNotIn("secret", state)
        for _ in range(6):
            result = self.guess(game, WRONG)[1]
        self.assertEqual((result["status"], result["guessesLeft"]), ("lost", 0))

    def test_no_hint_on_last_guess_or_finished_game(self):
        game = self.new_game()
        for _ in range(7):
            self.guess(game, WRONG)
        status, result = self.request("POST", game + "/hint")
        self.assertEqual(status, 409)
        self.assertIn("error", result)
        self.assertEqual(self.request("GET", game)[1]["guessesLeft"], 1)
        self.guess(game, WRONG)
        self.assertEqual(self.request("POST", game + "/hint")[0], 409)
        self.assertEqual(self.request("POST", "/games/nope/hint")[0], 404)

    def test_not_found(self):
        for method, path in (("GET", "/games/nope"), ("POST", "/games/nope/guesses"),
                             ("GET", "/nope")):
            status, result = self.request(method, path)
            self.assertEqual(status, 404)
            self.assertIn("error", result)

    def test_unsupported_method_is_json(self):
        status, result = self.request("DELETE", "/games")
        self.assertEqual(status, 501)
        self.assertIn("error", result)


if __name__ == "__main__":
    unittest.main()
