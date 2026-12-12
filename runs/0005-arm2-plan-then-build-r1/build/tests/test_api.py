import json
import unittest

from codeduel.api import Api
from codeduel.store import GameStore

SECRET = ["red", "blue", "green", "yellow"]
WRONG = ["orange"] * 4


def body(guess):
    return json.dumps({"guess": guess}).encode()


class ApiTest(unittest.TestCase):
    def setUp(self):
        self.api = Api(GameStore(lambda: tuple(SECRET)))
        self.id = self.api.handle("POST", "/games", b"")[1]["id"]

    def guess(self, raw):
        return self.api.handle("POST", f"/games/{self.id}/guesses", raw)

    def show(self):
        return self.api.handle("GET", f"/games/{self.id}", b"")

    def test_health(self):
        self.assertEqual(self.api.handle("GET", "/health?x=1", b""), (200, {"status": "ok"}))

    def test_create(self):
        status, game = self.api.handle("POST", "/games", b"{}")
        self.assertEqual(status, 201)
        game.pop("id")
        self.assertEqual(game, {"status": "in_progress", "maxGuesses": 8,
                                "guessesLeft": 8, "guesses": []})

    def test_guess_and_state_hide_the_secret_in_progress(self):
        status, reply = self.guess(body(["RED", "green", "orange", "orange"]))
        self.assertEqual((status, reply), (200, {
            "feedback": {"exact": 1, "partial": 1},
            "status": "in_progress", "guessesLeft": 7}))
        status, state = self.show()
        self.assertEqual(status, 200)
        self.assertNotIn("secret", state)
        self.assertEqual(state["guesses"], [{
            "guess": ["red", "green", "orange", "orange"],
            "feedback": {"exact": 1, "partial": 1}}])

    def test_secret_after_win(self):
        reply = self.guess(body(SECRET))[1]
        self.assertEqual((reply["status"], reply["secret"]), ("won", SECRET))
        self.assertEqual(self.show()[1]["secret"], SECRET)

    def test_secret_after_loss(self):
        for _ in range(8):
            reply = self.guess(body(WRONG))[1]
        self.assertEqual((reply["status"], reply["secret"]), ("lost", SECRET))
        self.assertEqual(self.show()[1]["secret"], SECRET)

    def test_bad_bodies_keep_the_turn(self):
        for raw in (b"", b"\xff", b"nope", b"[" * 60000, b"[]", b"{}",
                    b'{"guess": null}', body(["red"])):
            with self.subTest(raw=raw[:20]):
                status, reply = self.guess(raw)
                self.assertEqual(status, 400)
                self.assertIn("error", reply)
        self.assertEqual(self.show()[1]["guessesLeft"], 8)

    def test_error_order(self):
        status, _ = self.api.handle("POST", "/games/nope/guesses", b"junk")
        self.assertEqual(status, 404)
        self.guess(body(SECRET))
        self.assertEqual(self.guess(b"junk")[0], 409)
        self.assertEqual(self.guess(body(WRONG))[0], 409)

    def test_not_found(self):
        for method, path in (("GET", "/games/nope"), ("GET", "/games"), ("GET", "/"),
                             ("DELETE", "/health"), ("GET", f"/games/{self.id}/")):
            with self.subTest(method=method, path=path):
                status, reply = self.api.handle(method, path, b"")
                self.assertEqual(status, 404)
                self.assertIn("error", reply)
