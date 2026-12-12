import json
import threading
import unittest

from codeduel.api import handle
from codeduel.store import GameStore

SECRET = ("red", "blue", "green", "yellow")
RIGHT = list(SECRET)
WRONG = ["orange"] * 4

NO_GAME = (404, {"error": "We can't find that game."})
GAME_OVER = (409, {"error": "This game is over. Start a new game to play again."})
NO_PAGE = (404, {"error": "We can't find that page."})


class ApiTest(unittest.TestCase):
    def setUp(self):
        self.store = GameStore(new_secret=lambda: SECRET)

    def call(self, method, path, body=b""):
        return handle(self.store, method, path, body)

    def new_game(self):
        return self.call("POST", "/games")[1]["id"]

    def guess(self, game_id, guess):
        body = json.dumps({"guess": guess}).encode()
        return self.call("POST", f"/games/{game_id}/guesses", body)

    def state(self, game_id):
        return self.call("GET", f"/games/{game_id}")[1]

    def test_health(self):
        self.assertEqual(self.call("GET", "/health"), (200, {"status": "ok"}))

    def test_create_ignores_body(self):
        for body in (b"", b"{}", b"not json"):
            with self.subTest(body=body):
                status, game = self.call("POST", "/games", body)
                self.assertEqual(status, 201)
                self.assertEqual(game, {
                    "id": game["id"], "status": "in_progress",
                    "maxGuesses": 8, "guessesLeft": 8, "guesses": [],
                })

    def test_guess_and_state(self):
        game_id = self.new_game()
        feedback = {"exact": 1, "partial": 2}
        self.assertEqual(
            self.guess(game_id, ["RED", "Green", "blue", "orange"]),
            (200, {"feedback": feedback, "status": "in_progress", "guessesLeft": 7}),
        )
        self.assertEqual(self.call("GET", f"/games/{game_id}"), (200, {
            "id": game_id, "status": "in_progress",
            "maxGuesses": 8, "guessesLeft": 7,
            "guesses": [{"guess": ["red", "green", "blue", "orange"],
                         "feedback": feedback}],
        }))

    def test_extra_fields_and_query_string_are_ignored(self):
        game_id = self.new_game()
        body = json.dumps({"guess": WRONG, "extra": 1}).encode()
        status, _ = self.call("POST", f"/games/{game_id}/guesses?a=1", body)
        self.assertEqual(status, 200)
        self.assertEqual(self.call("GET", f"/games/{game_id}?a=/b")[0], 200)

    def test_secret_after_win(self):
        game_id = self.new_game()
        status, result = self.guess(game_id, RIGHT)
        self.assertEqual((status, result["status"]), (200, "won"))
        self.assertEqual(result["secret"], RIGHT)
        self.assertEqual(self.state(game_id)["secret"], RIGHT)
        self.assertEqual(self.guess(game_id, WRONG), GAME_OVER)

    def test_secret_only_after_loss(self):
        game_id = self.new_game()
        for _ in range(7):
            self.assertNotIn("secret", self.guess(game_id, WRONG)[1])
            self.assertNotIn("secret", self.state(game_id))
        result = self.guess(game_id, WRONG)[1]
        self.assertEqual((result["status"], result["secret"]), ("lost", RIGHT))
        self.assertEqual(self.state(game_id)["secret"], RIGHT)
        self.assertEqual(self.guess(game_id, WRONG), GAME_OVER)

    def test_bad_bodies_are_400_and_use_no_guess(self):
        game_id = self.new_game()
        bodies = (
            b"", b"not json", b"\xff\xfe\xfa", b"[" * 100_000, b"9" * 10_000,
            b"[]", b"null", b'"red"', b"{}", b'{"guess": null}',
            b'{"guess": ["red"]}', b'{"guess": ["pink","red","red","red"]}',
        )
        for body in bodies:
            with self.subTest(body=body[:40]):
                status, payload = self.call(
                    "POST", f"/games/{game_id}/guesses", body)
                self.assertEqual(status, 400)
                self.assertEqual(list(payload), ["error"])
        self.assertEqual(self.state(game_id)["guessesLeft"], 8)

    def test_400_carries_the_rule_message(self):
        game_id = self.new_game()
        self.assertEqual(self.guess(game_id, []),
                         (400, {"error": "Pick exactly 4 colours."}))

    def test_unknown_game(self):
        self.assertEqual(self.call("GET", "/games/nope"), NO_GAME)
        self.assertEqual(self.guess("nope", WRONG), NO_GAME)
        self.assertEqual(self.call("POST", "/games/nope/guesses", b"bad"), NO_GAME)

    def test_bad_body_on_finished_game_is_409(self):
        game_id = self.new_game()
        self.guess(game_id, RIGHT)
        self.assertEqual(
            self.call("POST", f"/games/{game_id}/guesses", b"bad"), GAME_OVER)

    def test_unknown_pages(self):
        game_id = self.new_game()
        requests = (
            ("GET", "/"), ("GET", "/games"), ("GET", "/games/"),
            ("GET", "/health/"), ("POST", "/health"), ("POST", "/games/"),
            ("GET", f"/games/{game_id}/"), ("POST", f"/games/{game_id}"),
            ("GET", f"/games/{game_id}/guesses"),
            ("POST", f"/games/{game_id}/guesses/"),
            ("DELETE", f"/games/{game_id}"),
        )
        for method, path in requests:
            with self.subTest(method=method, path=path):
                self.assertEqual(self.call(method, path), NO_PAGE)

    def test_games_are_independent(self):
        first, second = self.new_game(), self.new_game()
        self.guess(first, RIGHT)
        self.assertEqual(self.state(second)["status"], "in_progress")
        self.assertEqual(self.state(second)["guessesLeft"], 8)

    def test_simultaneous_guesses_respect_the_limit(self):
        game_id = self.new_game()
        count = 50
        start = threading.Barrier(count)
        statuses = []

        def play():
            start.wait()
            statuses.append(self.guess(game_id, WRONG)[0])

        threads = [threading.Thread(target=play) for _ in range(count)]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join()
        self.assertEqual(sorted(statuses), [200] * 8 + [409] * (count - 8))


if __name__ == "__main__":
    unittest.main()
