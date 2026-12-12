import json
import unittest
from unittest import mock

from codeduel import api
from codeduel.store import Stores

SECRET = ("red", "blue", "green", "yellow")


def body(guess):
    return json.dumps({"guess": guess}).encode()


RIGHT = body(list(SECRET))
WRONG = body(["purple"] * 4)


class ApiTests(unittest.TestCase):
    def setUp(self):
        self.stores = Stores()
        with mock.patch("codeduel.rules.new_secret", return_value=SECRET):
            code, self.created = api.handle(self.stores, "POST", "/games", b"")
        self.assertEqual(code, 201)
        self.url = f"/games/{self.created['id']}"

    def call(self, method, path, data=b""):
        return api.handle(self.stores, method, path, data)

    def guess(self, data):
        return self.call("POST", self.url + "/guesses", data)

    def test_health(self):
        self.assertEqual(self.call("GET", "/health"), (200, {"status": "ok"}))

    def test_new_game(self):
        self.assertEqual(self.created, {
            "id": self.created["id"], "status": "in_progress",
            "maxGuesses": 8, "guessesLeft": 8, "guesses": [],
        })
        self.assertEqual(self.call("POST", "/games", b'{"x": 1}')[0], 201)

    def test_secret_hidden_while_in_progress(self):
        self.assertEqual(self.guess(body(["RED", "green", "purple", "purple"])), (200, {
            "feedback": {"exact": 1, "partial": 1},
            "status": "in_progress", "guessesLeft": 7,
        }))
        code, game = self.call("GET", self.url + "?x=1")
        self.assertEqual(code, 200)
        self.assertNotIn("secret", game)
        self.assertEqual(game["guesses"], [{
            "guess": ["red", "green", "purple", "purple"],
            "feedback": {"exact": 1, "partial": 1},
        }])

    def test_secret_shown_after_a_win(self):
        code, result = self.guess(RIGHT)
        self.assertEqual((code, result["status"]), (200, "won"))
        self.assertEqual(result["secret"], list(SECRET))
        self.assertEqual(self.call("GET", self.url)[1]["secret"], list(SECRET))

    def test_secret_shown_after_a_loss(self):
        for _ in range(8):
            code, result = self.guess(WRONG)
        self.assertEqual(result["status"], "lost")
        self.assertEqual(result["secret"], list(SECRET))
        self.assertEqual(self.call("GET", self.url)[1]["secret"], list(SECRET))

    def assertError(self, response, code):
        self.assertEqual(response[0], code, response)
        self.assertEqual(list(response[1]), ["error"])

    def test_not_found(self):
        self.assertError(self.call("GET", "/games/nope"), 404)
        self.assertError(self.call("POST", "/games/nope/guesses", RIGHT), 404)
        self.assertError(self.call("GET", "/nope"), 404)
        self.assertError(self.call("GET", self.url + "/"), 404)

    def test_wrong_method(self):
        self.assertError(self.call("POST", "/health"), 405)
        self.assertError(self.call("GET", "/games"), 405)
        self.assertError(self.call("DELETE", self.url), 405)

    def test_bad_bodies(self):
        bad = [b"", b"{", b"\xff", b"[]", b"1", b"null", b"[" * 4000]
        for data in bad:
            with self.subTest(data=data[:10]):
                self.assertError(self.guess(data), 400)
                if data:
                    self.assertError(self.call("POST", "/games", data), 400)
        self.assertError(self.guess(b"{}"), 400)
        self.assertError(self.guess(body(["pink"] * 4)), 400)
        self.assertEqual(self.call("GET", self.url)[1]["guessesLeft"], 8)

    def test_check_order(self):
        self.assertError(self.call("POST", "/games/nope/guesses", b"{"), 404)
        self.guess(RIGHT)
        self.assertError(self.guess(b"{"), 400)
        self.assertError(self.guess(b"{}"), 409)
        self.assertError(self.guess(RIGHT), 409)


if __name__ == "__main__":
    unittest.main()
