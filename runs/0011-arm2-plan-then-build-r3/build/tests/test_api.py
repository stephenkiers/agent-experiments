import json
import threading
import unittest
from unittest import mock

from codeduel import api
from codeduel.state import AppState

SECRET = ("red", "blue", "green", "yellow")


def body(guess):
    return json.dumps({"guess": list(guess)}).encode()


RIGHT = body(SECRET)
WRONG = body(["orange"] * 4)


class ApiTest(unittest.TestCase):
    def setUp(self):
        patcher = mock.patch("codeduel.rules.new_secret", return_value=SECRET)
        patcher.start()
        self.addCleanup(patcher.stop)
        self.state = AppState()

    def call(self, method, path, data=b""):
        return api.handle(self.state, method, path, data)

    def new_game(self):
        return self.call("POST", "/games")[1]["id"]

    def guess(self, game_id, data):
        return self.call("POST", f"/games/{game_id}/guesses", data)

    def test_health_and_query_string(self):
        self.assertEqual(self.call("GET", "/health?x=1"), (200, {"status": "ok"}))

    def test_create(self):
        for data in (b"", b"{}", b"not json"):
            status, game = self.call("POST", "/games", data)
            self.assertEqual(status, 201)
            self.assertEqual(game, {
                "id": game["id"], "status": "in_progress",
                "maxGuesses": 8, "guessesLeft": 8, "guesses": [],
            })

    def test_win_reveals_secret_in_both_responses(self):
        game_id = self.new_game()
        status, result = self.guess(game_id, WRONG)
        self.assertEqual((status, result), (200, {
            "feedback": {"exact": 0, "partial": 0},
            "status": "in_progress", "guessesLeft": 7,
        }))
        self.assertNotIn("secret", self.call("GET", f"/games/{game_id}")[1])

        upper = body(c.upper() for c in SECRET)
        result = self.guess(game_id, upper)[1]
        self.assertEqual((result["status"], result["secret"]), ("won", list(SECRET)))
        view = self.call("GET", f"/games/{game_id}")[1]
        self.assertEqual(view["secret"], list(SECRET))
        self.assertEqual(view["guesses"][1], {
            "guess": list(SECRET), "feedback": {"exact": 4, "partial": 0},
        })

    def test_loss_reveals_secret_then_409(self):
        game_id = self.new_game()
        for _ in range(8):
            result = self.guess(game_id, WRONG)[1]
        self.assertEqual((result["status"], result["secret"]), ("lost", list(SECRET)))
        for data in (RIGHT, b"not json", b""):
            self.assertEqual(self.guess(game_id, data)[0], 409)

    def test_bad_guesses_keep_the_turn(self):
        game_id = self.new_game()
        for data in (b"", b"not json", b"\xff", b"[]", b"{}", b'{"guess": "red"}',
                     b"[" * 10000, body(["red"]), body(["pink"] * 4)):
            with self.subTest(data=data[:30]):
                status, result = self.guess(game_id, data)
                self.assertEqual(status, 400)
                self.assertEqual(list(result), ["error"])
        self.assertEqual(self.call("GET", f"/games/{game_id}")[1]["guessesLeft"], 8)

    def test_extra_fields_ignored(self):
        data = json.dumps({"guess": list(SECRET), "extra": 1}).encode()
        self.assertEqual(self.guess(self.new_game(), data)[0], 200)

    def test_not_found(self):
        for method, path in [("GET", "/games/nope"), ("POST", "/games/nope/guesses"),
                             ("GET", "/nope"), ("GET", "/games/"), ("GET", "/health/")]:
            with self.subTest(path=path):
                self.assertEqual(self.call(method, path, b"bad")[0], 404)

    def test_wrong_method(self):
        for method, path in [("POST", "/health"), ("GET", "/games"),
                             ("DELETE", "/games/x"), ("GET", "/games/x/guesses")]:
            with self.subTest(method=method, path=path):
                self.assertEqual(self.call(method, path)[0], 405)

    def test_games_are_independent(self):
        first, second = self.new_game(), self.new_game()
        self.assertNotEqual(first, second)
        self.guess(first, RIGHT)
        self.assertEqual(self.call("GET", f"/games/{second}")[1]["guessesLeft"], 8)

    def test_simultaneous_guesses(self):
        game_id = self.new_game()
        statuses = []
        threads = [
            threading.Thread(target=lambda: statuses.append(self.guess(game_id, WRONG)[0]))
            for _ in range(40)
        ]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join()
        self.assertEqual(sorted(statuses), [200] * 8 + [409] * 32)
