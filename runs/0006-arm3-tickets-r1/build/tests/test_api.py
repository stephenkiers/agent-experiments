import json
import unittest

from codeduel.api import handle
from codeduel.registry import GameRegistry

SECRET = ("red", "blue", "green", "yellow")
WRONG = ["purple"] * 4
STATE_KEYS = {"id", "status", "maxGuesses", "guessesLeft", "guesses"}
GUESS_KEYS = {"feedback", "status", "guessesLeft"}


class ApiTest(unittest.TestCase):
    def setUp(self):
        self.registry = GameRegistry(secret_factory=lambda: SECRET)

    def call(self, method, path, body=b""):
        return handle(self.registry, method, path, body)

    def new_game(self):
        return self.call("POST", "/games")[1]["id"]

    def guess(self, game_id, colours):
        body = json.dumps({"guess": colours}).encode()
        return self.call("POST", f"/games/{game_id}/guesses", body)

    def state(self, game_id):
        return self.call("GET", f"/games/{game_id}")[1]

    def test_health(self):
        self.assertEqual(self.call("GET", "/health"), (200, {"status": "ok"}))

    def test_create_ignores_body(self):
        for body in (b"", b"{}", b"not json", b"\xff"):
            status, payload = self.call("POST", "/games", body)
            self.assertEqual(status, 201)
            self.assertEqual(set(payload), STATE_KEYS)
            self.assertEqual(payload["status"], "in_progress")
            self.assertEqual(payload["maxGuesses"], 8)
            self.assertEqual(payload["guessesLeft"], 8)
            self.assertEqual(payload["guesses"], [])

    def test_guess_and_get(self):
        game_id = self.new_game()
        status, payload = self.guess(game_id, ["RED", "Green", "purple", "purple"])
        self.assertEqual(status, 200)
        self.assertEqual(set(payload), GUESS_KEYS)
        self.assertEqual(payload["feedback"], {"exact": 1, "partial": 1})
        self.assertEqual(payload["guessesLeft"], 7)

        status, payload = self.call("GET", f"/games/{game_id}")
        self.assertEqual(status, 200)
        self.assertEqual(set(payload), STATE_KEYS)
        self.assertEqual(
            payload["guesses"],
            [
                {
                    "guess": ["red", "green", "purple", "purple"],
                    "feedback": {"exact": 1, "partial": 1},
                }
            ],
        )

    def test_win(self):
        game_id = self.new_game()
        self.assertNotIn("secret", self.guess(game_id, WRONG)[1])
        self.assertNotIn("secret", self.state(game_id))
        status, payload = self.guess(game_id, list(SECRET))
        self.assertEqual(status, 200)
        self.assertEqual(set(payload), GUESS_KEYS | {"secret"})
        self.assertEqual(payload["status"], "won")
        self.assertEqual(payload["secret"], list(SECRET))
        state = self.state(game_id)
        self.assertEqual(set(state), STATE_KEYS | {"secret"})
        self.assertEqual(state["secret"], list(SECRET))

    def test_loss(self):
        game_id = self.new_game()
        for _ in range(7):
            payload = self.guess(game_id, WRONG)[1]
            self.assertNotIn("secret", payload)
            self.assertNotIn("secret", self.state(game_id))
        payload = self.guess(game_id, WRONG)[1]
        self.assertEqual((payload["status"], payload["guessesLeft"]), ("lost", 0))
        self.assertEqual(payload["secret"], list(SECRET))
        self.assertEqual(self.state(game_id)["secret"], list(SECRET))

    def test_bad_guess_keeps_the_turn(self):
        game_id = self.new_game()
        path = f"/games/{game_id}/guesses"
        bodies = (
            b"",
            b"not json",
            b"\xff",
            b"[]",
            b"{}",
            b'{"guess": ["red"]}',
            b"[" * 100_000,
        )
        for body in bodies:
            status, payload = self.call("POST", path, body)
            self.assertEqual((status, set(payload)), (400, {"error"}), body[:20])
        self.assertEqual(self.state(game_id)["guessesLeft"], 8)

    def test_extra_keys_are_ignored(self):
        body = json.dumps({"guess": WRONG, "extra": 1}).encode()
        path = f"/games/{self.new_game()}/guesses"
        self.assertEqual(self.call("POST", path, body)[0], 200)

    def test_unknown_game(self):
        for method, path in (
            ("GET", "/games/nope"),
            ("POST", "/games/nope/guesses"),
        ):
            status, payload = self.call(method, path, b"not json")
            self.assertEqual((status, set(payload)), (404, {"error"}))

    def test_finished_game(self):
        game_id = self.new_game()
        self.guess(game_id, list(SECRET))
        for body in (b"not json", json.dumps({"guess": WRONG}).encode()):
            status, payload = self.call("POST", f"/games/{game_id}/guesses", body)
            self.assertEqual((status, set(payload)), (409, {"error"}))

    def test_query_string_is_ignored(self):
        self.assertEqual(self.call("GET", "/health?x=1")[0], 200)

    def test_other_requests_are_not_found(self):
        game_id = self.new_game()
        for method, path in (
            ("GET", "/"),
            ("GET", "/games"),
            ("GET", "/health/"),
            ("POST", "/games/"),
            ("GET", f"/games/{game_id}/"),
            ("GET", f"/games/{game_id}/guesses"),
            ("POST", f"/games/{game_id}"),
            ("DELETE", f"/games/{game_id}"),
        ):
            status, payload = self.call(method, path)
            self.assertEqual((status, set(payload)), (404, {"error"}), path)

    def test_games_are_independent(self):
        first, second = self.new_game(), self.new_game()
        self.assertNotEqual(first, second)
        self.guess(first, list(SECRET))
        state = self.state(second)
        self.assertEqual((state["status"], state["guessesLeft"]), ("in_progress", 8))
        self.assertEqual(state["guesses"], [])


if __name__ == "__main__":
    unittest.main()
