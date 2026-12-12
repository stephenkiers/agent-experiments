"""Hints in practice games over real HTTP."""

from tests import test_http
from tests.test_http import HARD_SECRET, SECRET, WRONG


class HintTest(test_http.ServerTestCase):
    def new_game(self, difficulty="normal"):
        game = self.call("POST", "/games", {"difficulty": difficulty})[1]
        return "/games/" + game["id"]

    def test_two_hints_then_refused_and_kept_after_restart(self):
        for difficulty, secret, limit in (("normal", SECRET, 8), ("hard", HARD_SECRET, 10)):
            with self.subTest(difficulty=difficulty):
                game = self.new_game(difficulty)
                hints = []
                for left in (limit - 1, limit - 2):
                    status, result = self.call("POST", game + "/hint")
                    self.assertEqual(status, 200)
                    self.assertEqual((result["guessesLeft"], result["status"]),
                                     (left, "in_progress"))
                    self.assertEqual(result["colour"], secret[result["position"]])
                    hints.append({k: result[k] for k in ("position", "colour")})
                self.assertNotEqual(hints[0]["position"], hints[1]["position"])
                self.assertEqual(self.call("POST", game + "/hint")[0], 409)
                self.stop_server()
                self.start_server()
                state = self.call("GET", game)[1]
                self.assertEqual((state["hints"], state["guesses"], state["guessesLeft"]),
                                 (hints, [], limit - 2))

    def test_hint_counts_towards_losing_and_last_guess_is_kept(self):
        game = self.new_game()
        self.call("POST", game + "/hint")
        for _ in range(6):
            self.call("POST", game + "/guesses", {"guess": WRONG})
        self.assertEqual(self.call("POST", game + "/hint")[0], 409)
        self.assertEqual(self.call("GET", game)[1]["guessesLeft"], 1)
        result = self.call("POST", game + "/guesses", {"guess": WRONG})[1]
        self.assertEqual((result["status"], result["guessesLeft"]), ("lost", 0))
        self.assertEqual(self.call("POST", game + "/hint")[0], 409)

    def test_unknown_game(self):
        self.assertEqual(self.call("POST", "/games/nope/hint")[0], 404)
