import json
import threading
import unittest
from http.client import HTTPConnection

from codeduel.game import GameStore
from codeduel.server import Handler, create_server

SECRET = ("red", "red", "blue", "green")
WRONG = {"guess": ["purple"] * 4}
RIGHT = {"guess": ["RED", "Red", "blue", "GREEN"]}


class HttpTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        Handler.log_message = lambda *args: None
        cls.server = create_server("127.0.0.1", 0, GameStore(lambda: SECRET))
        threading.Thread(target=cls.server.serve_forever, daemon=True).start()

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()

    def call(self, method, path, body=None):
        if isinstance(body, dict):
            body = json.dumps(body)
        connection = HTTPConnection("127.0.0.1", self.server.server_address[1], timeout=5)
        try:
            connection.request(method, path, body)
            response = connection.getresponse()
            return response.status, json.loads(response.read())
        finally:
            connection.close()

    def new_game(self):
        status, game = self.call("POST", "/games")
        self.assertEqual(status, 201)
        return f"/games/{game['id']}"

    def test_health(self):
        self.assertEqual(self.call("GET", "/health")[0], 200)

    def test_new_game_hides_secret(self):
        status, game = self.call("POST", "/games", {})
        self.assertEqual(status, 201)
        self.assertEqual(game, {"id": game["id"], "status": "in_progress",
                                "maxGuesses": 8, "guessesLeft": 8, "guesses": []})

    def test_win(self):
        url = self.new_game()
        status, reply = self.call("POST", url + "/guesses", RIGHT)
        self.assertEqual((status, reply["status"], reply["guessesLeft"]), (200, "won", 7))
        self.assertEqual(reply["secret"], list(SECRET))
        state = self.call("GET", url)[1]
        self.assertEqual(state["secret"], list(SECRET))
        self.assertEqual(state["guesses"][0]["guess"], list(SECRET))
        self.assertEqual(self.call("POST", url + "/guesses", RIGHT)[0], 409)

    def test_lose_after_eight_guesses(self):
        url = self.new_game()
        for left in range(7, 0, -1):
            reply = self.call("POST", url + "/guesses", WRONG)[1]
            self.assertEqual((reply["status"], reply["guessesLeft"]), ("in_progress", left))
            self.assertNotIn("secret", reply)
            self.assertNotIn("secret", self.call("GET", url)[1])
        reply = self.call("POST", url + "/guesses", WRONG)[1]
        self.assertEqual((reply["status"], reply["guessesLeft"]), ("lost", 0))
        self.assertEqual(reply["secret"], list(SECRET))
        self.assertEqual(self.call("GET", url)[1]["secret"], list(SECRET))
        self.assertEqual(self.call("POST", url + "/guesses", WRONG)[0], 409)

    def test_invalid_guess_keeps_the_turn(self):
        url = self.new_game()
        for body in (None, "", "not json", "[1]", "{}", "[" * 5000, b"\xff",
                     {"guess": ["pink"] * 4}, "x" * 20_000):
            with self.subTest(body=str(body)[:20]):
                status, reply = self.call("POST", url + "/guesses", body)
                self.assertEqual(status, 400)
                self.assertIn("error", reply)
        self.assertEqual(self.call("GET", url)[1]["guessesLeft"], 8)

    def test_unknown_things(self):
        for method, path in (("GET", "/games/nope"), ("POST", "/games/nope/guesses"),
                             ("GET", "/nope")):
            with self.subTest(path=path):
                status, reply = self.call(method, path, WRONG if method == "POST" else None)
                self.assertEqual(status, 404)
                self.assertIn("error", reply)

    def test_unsupported_method_replies_in_json(self):
        status, reply = self.call("DELETE", "/games")
        self.assertEqual(status, 501)
        self.assertIn("error", reply)

    def test_simultaneous_guesses_never_exceed_the_limit(self):
        url = self.new_game()
        statuses = []
        threads = [threading.Thread(
            target=lambda: statuses.append(self.call("POST", url + "/guesses", WRONG)[0]))
            for _ in range(20)]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join()
        self.assertEqual(sorted(statuses), [200] * 8 + [409] * 12)
