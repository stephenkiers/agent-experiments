"""Hidden black-box tests for change round 2: hints. Never shown to an agent under test."""
import unittest
import bench
from bench import A, B, MISS, HA, HB, HMISS, HARD, P, Acct, Duel, beat, call, ref_score, uname  # noqa: F401


def game_with_misses(n, body=None):
    """A practice game still in progress after n missed guesses."""
    miss = HMISS if body else MISS
    while True:
        _, game = call("POST", "/games", body or {})
        results = [call("POST", f"/games/{game['id']}/guesses", {"guess": miss}) for _ in range(n)]
        if all(s == 200 and b["status"] == "in_progress" for s, b in results):
            return game["id"]


def hint(gid):
    return call("POST", f"/games/{gid}/hint", {})


def state(gid):
    return call("GET", f"/games/{gid}")[1]


class Hints(unittest.TestCase):
    def test_hint_shape_and_cost(self):
        gid = game_with_misses(0)
        self.assertEqual(state(gid)["hints"], [])
        status, body = hint(gid)
        self.assertEqual(status, 200)
        self.assertIn(body["position"], range(4))
        self.assertEqual((body["guessesLeft"], body["status"]), (7, "in_progress"))
        s = state(gid)
        self.assertEqual(s["guessesLeft"], 7)
        self.assertEqual(s["guesses"], [])
        self.assertEqual(s["hints"], [{"position": body["position"], "colour": body["colour"]}])

    def test_hints_tell_the_truth(self):
        gid = game_with_misses(0)
        hints = [hint(gid)[1] for _ in range(2)]
        for _ in range(6):
            call("POST", f"/games/{gid}/guesses", {"guess": MISS})
        s = state(gid)
        self.assertIn("secret", s)
        for h in hints:
            self.assertEqual(s["secret"][h["position"]], h["colour"])

    def test_two_hints_then_409(self):
        gid = game_with_misses(1)
        first, second = hint(gid), hint(gid)
        self.assertEqual((first[0], second[0]), (200, 200))
        self.assertNotEqual(first[1]["position"], second[1]["position"])
        self.assertEqual(second[1]["guessesLeft"], 5)
        self.assertEqual(hint(gid)[0], 409)
        s = state(gid)
        self.assertEqual((s["guessesLeft"], len(s["hints"])), (5, 2))

    def test_hints_use_up_the_game(self):
        gid = game_with_misses(5)
        hint(gid), hint(gid)
        status, body = call("POST", f"/games/{gid}/guesses", {"guess": MISS})
        self.assertEqual(status, 200)
        self.assertIn(body["status"], ("lost", "won"))
        self.assertEqual(body["guessesLeft"], 0)

    def test_no_hint_on_the_last_guess(self):
        gid = game_with_misses(7)
        self.assertEqual(hint(gid)[0], 409)
        self.assertEqual(state(gid)["guessesLeft"], 1)

    def test_no_hint_on_a_finished_game(self):
        _, game = call("POST", "/games", {})
        for _ in range(8):
            call("POST", f"/games/{game['id']}/guesses", {"guess": MISS})
        self.assertEqual(hint(game["id"])[0], 409)

    def test_hint_for_unknown_game_is_404(self):
        self.assertEqual(hint("no-such-game")[0], 404)

    def test_hint_in_a_hard_game(self):
        gid = game_with_misses(0, {"difficulty": "hard"})
        positions = [hint(gid)[1]["position"] for _ in range(2)]
        self.assertEqual(len(set(positions)), 2)
        self.assertTrue(set(positions) <= set(range(5)))
        self.assertEqual(state(gid)["guessesLeft"], 8)
