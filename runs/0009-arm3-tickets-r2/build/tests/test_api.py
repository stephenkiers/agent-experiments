import json
import unittest

from codeduel.api import handle
from codeduel.app import App
from codeduel.store import GameStore

SECRET = ("red", "blue", "green", "yellow")
WRONG = ["orange", "orange", "orange", "orange"]


class ApiTest(unittest.TestCase):
    def setUp(self):
        self.app = App(games=GameStore(new_secret=lambda: SECRET))

    def create(self, body=b""):
        status, state = handle(self.app, "POST", "/games", body)
        self.assertEqual(status, 201)
        return state

    def guess(self, game_id, colours):
        body = json.dumps({"guess": colours}).encode()
        return handle(self.app, "POST", f"/games/{game_id}/guesses", body)

    def get(self, game_id):
        return handle(self.app, "GET", f"/games/{game_id}", b"")

    def test_health(self):
        self.assertEqual(handle(self.app, "GET", "/health?x=1", b""),
                         (200, {"status": "ok"}))

    def test_create_guess_get(self):
        for body in (b"", b"{}"):
            state = self.create(body)
            game_id = state["id"]
            self.assertEqual(state, {
                "id": game_id, "status": "in_progress", "maxGuesses": 8,
                "guessesLeft": 8, "guesses": []})
            colours = ["red", "green", "blue", "orange"]
            feedback = {"exact": 1, "partial": 2}
            self.assertEqual(self.guess(game_id, colours), (200, {
                "feedback": feedback, "status": "in_progress", "guessesLeft": 7}))
            self.assertEqual(self.get(game_id), (200, {
                "id": game_id, "status": "in_progress", "maxGuesses": 8,
                "guessesLeft": 7,
                "guesses": [{"guess": colours, "feedback": feedback}]}))

    def test_win(self):
        game_id = self.create()["id"]
        self.assertEqual(self.guess(game_id, list(SECRET)), (200, {
            "feedback": {"exact": 4, "partial": 0}, "status": "won",
            "guessesLeft": 7, "secret": list(SECRET)}))
        self.assertEqual(self.get(game_id)[1]["secret"], list(SECRET))
        self.assertEqual(self.guess(game_id, WRONG)[0], 409)

    def test_loss(self):
        game_id = self.create()["id"]
        for _ in range(7):
            self.assertNotIn("secret", self.guess(game_id, WRONG)[1])
            self.assertNotIn("secret", self.get(game_id)[1])
        result = self.guess(game_id, WRONG)[1]
        self.assertEqual((result["status"], result["guessesLeft"], result["secret"]),
                         ("lost", 0, list(SECRET)))
        self.assertEqual(self.get(game_id)[1]["secret"], list(SECRET))
        self.assertEqual(self.guess(game_id, WRONG)[0], 409)

    def test_mixed_case(self):
        game_id = self.create()["id"]
        self.guess(game_id, ["RED", "Blue", "gReEn", "orange"])
        self.assertEqual(self.get(game_id)[1]["guesses"][0]["guess"],
                         ["red", "blue", "green", "orange"])

    def test_bad_requests_do_not_use_a_turn(self):
        game_id = self.create()["id"]
        bodies = [
            b"", b"nope", b"\xff", '{"guess": []}'.encode("utf-16"),
            b"[" * 100_000, b"[]", b"{}", b'{"guess": "red"}',
            b'{"guess": ["red"]}', b'{"guess": ["red", "red", "red", "pink"]}',
            b'{"guess": ["red", "red", "red", " red"]}',
            b'{"guess": ["red", "red", "red", 1]}',
        ]
        for body in bodies:
            with self.subTest(body=body[:50]):
                status, payload = handle(
                    self.app, "POST", f"/games/{game_id}/guesses", body)
                self.assertEqual(status, 400)
                self.assertEqual(list(payload), ["error"])
                self.assertEqual(self.get(game_id)[1]["guessesLeft"], 8)

    def test_not_found(self):
        game_id = self.create()["id"]
        requests = [
            ("GET", "/games/nope"), ("POST", "/games/nope/guesses"),
            ("GET", "/"), ("GET", "/games"), ("GET", "/games/"),
            ("POST", "/health"), ("GET", f"/games/{game_id}/guesses"),
            ("GET", f"/games/{game_id}/"),
        ]
        for method, path in requests:
            with self.subTest(method=method, path=path):
                status, payload = handle(self.app, method, path, b"bad")
                self.assertEqual(status, 404)
                self.assertEqual(list(payload), ["error"])


if __name__ == "__main__":
    unittest.main()
