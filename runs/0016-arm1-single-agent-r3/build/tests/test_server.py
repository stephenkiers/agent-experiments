import json
import threading
import unittest
from http.client import HTTPConnection

from codeduel.server import Handler, create_server

SECRET = ["red", "blue", "green", "yellow"]


class ServerTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        Handler.log_message = lambda *args: None
        cls.server = create_server("127.0.0.1", 0, make_secret=lambda rules: SECRET)
        threading.Thread(target=cls.server.serve_forever, daemon=True).start()

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()

    def call(self, method, path, body=None):
        connection = HTTPConnection(*self.server.server_address, timeout=5)
        connection.request(method, path, body)
        response = connection.getresponse()
        result = response.status, json.loads(response.read())
        connection.close()
        return result

    def guess(self, game_id, colours):
        return self.call("POST", f"/games/{game_id}/guesses", json.dumps({"guess": colours}))

    def test_health(self):
        self.assertEqual(self.call("GET", "/health")[0], 200)

    def test_hint(self):
        game_id = self.call("POST", "/games")[1]["id"]
        url = f"/games/{game_id}/hint"
        status, hint = self.call("POST", url)
        self.assertEqual((status, hint["guessesLeft"]), (200, 7))
        self.assertEqual(self.call("POST", url)[0], 200)
        self.assertEqual(self.call("POST", url)[0], 409)
        self.assertEqual(len(self.call("GET", f"/games/{game_id}")[1]["hints"]), 2)
        self.assertEqual(self.call("POST", "/games/nope/hint")[0], 404)

    def test_full_game(self):
        status, game = self.call("POST", "/games", "{}")
        self.assertEqual(status, 201)
        game_id = game["id"]
        self.assertEqual(
            game,
            {
                "id": game_id,
                "owner": None,
                "status": "in_progress",
                "difficulty": "normal",
                "maxGuesses": 8,
                "guessesLeft": 8,
                "guesses": [],
                "hints": [],
            },
        )

        status, result = self.guess(game_id, ["blue", "red", "green", "purple"])
        self.assertEqual(status, 200)
        self.assertEqual(
            result,
            {"feedback": {"exact": 1, "partial": 2}, "status": "in_progress", "guessesLeft": 7},
        )
        self.assertNotIn("secret", self.call("GET", f"/games/{game_id}")[1])

        status, result = self.guess(game_id, [c.upper() for c in SECRET])
        self.assertEqual((result["status"], result["secret"]), ("won", SECRET))
        state = self.call("GET", f"/games/{game_id}")[1]
        self.assertEqual(state["secret"], SECRET)
        self.assertEqual(state["guesses"][1]["guess"], SECRET)
        self.assertEqual(self.guess(game_id, SECRET)[0], 409)

    def test_lost_game_shows_secret(self):
        game_id = self.call("POST", "/games")[1]["id"]
        for _ in range(8):
            result = self.guess(game_id, ["purple"] * 4)[1]
        self.assertEqual((result["status"], result["secret"]), ("lost", SECRET))
        self.assertEqual(self.call("GET", f"/games/{game_id}")[1]["secret"], SECRET)

    def test_errors(self):
        game_id = self.call("POST", "/games")[1]["id"]
        for body in (None, "nonsense", "[]", "{}", "[" * 5000, b"\xff", "x" * 20_000):
            with self.subTest(body=body and body[:10]):
                status, error = self.call("POST", f"/games/{game_id}/guesses", body)
                self.assertEqual(status, 400)
                self.assertIn("error", error)
        self.assertEqual(self.call("GET", f"/games/{game_id}")[1]["guessesLeft"], 8)
        self.assertEqual(self.call("GET", "/games/nope")[0], 404)
        self.assertEqual(self.guess("nope", SECRET)[0], 404)
        self.assertEqual(self.call("GET", "/nope")[0], 404)
        self.assertIn("error", self.call("DELETE", "/games")[1])


if __name__ == "__main__":
    unittest.main()
