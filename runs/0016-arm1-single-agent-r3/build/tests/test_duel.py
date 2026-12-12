import unittest

from codeduel.duel import Conflict, Duel
from codeduel.game import InvalidCode
from codeduel.players import InvalidName, parse_name

HOST_SECRET = ["red", "red", "blue", "green"]
JOINER_SECRET = ["orange", "yellow", "yellow", "blue"]
WRONG = ["purple"] * 4


def started():
    duel = Duel("host")
    duel.join("joiner")
    duel.set_secret("host", HOST_SECRET)
    duel.set_secret("joiner", JOINER_SECRET)
    return duel


def play_round(duel, joiner_cracks=False, host_cracks=False):
    duel.guess("joiner", HOST_SECRET if joiner_cracks else WRONG)
    duel.guess("host", JOINER_SECRET if host_cracks else WRONG)


class DuelTest(unittest.TestCase):
    def assert_result(self, duel, winner, draw):
        self.assertEqual(
            (duel.status, duel.winner, duel.draw, duel.turn), ("finished", winner, draw, None)
        )

    def test_joiner_goes_first_and_turns_alternate(self):
        duel = started()
        self.assertEqual(duel.turn, "joiner")
        with self.assertRaises(Conflict):
            duel.guess("host", WRONG)
        duel.guess("joiner", WRONG)
        self.assertEqual(duel.turn, "host")

    def test_results_in_first_and_last_round(self):
        for earlier in (0, 7):
            for joiner, host, winner in (
                (True, False, "joiner"),
                (False, True, "host"),
                (True, True, None),
            ):
                with self.subTest(earlier=earlier, joiner=joiner, host=host):
                    duel = started()
                    for _ in range(earlier):
                        play_round(duel)
                    play_round(duel, joiner, host)
                    self.assert_result(duel, winner, winner is None)

    def test_host_gets_a_last_turn(self):
        duel = started()
        duel.guess("joiner", HOST_SECRET)
        self.assertEqual((duel.status, duel.turn, duel.winner), ("in_progress", "host", None))

    def test_draw_when_nobody_cracks_it(self):
        duel = started()
        for _ in range(8):
            play_round(duel)
        self.assert_result(duel, None, True)
        with self.assertRaises(Conflict):
            duel.guess("joiner", WRONG)

    def test_secret_is_locked_and_invalid_code_costs_nothing(self):
        duel = Duel("host")
        with self.assertRaises(Conflict):
            duel.set_secret("host", HOST_SECRET)
        duel.join("joiner")
        with self.assertRaises(InvalidCode):
            duel.set_secret("host", ["pink"] * 4)
        duel.set_secret("host", HOST_SECRET)
        with self.assertRaises(Conflict):
            duel.set_secret("host", WRONG)
        duel.set_secret("joiner", JOINER_SECRET)
        with self.assertRaises(InvalidCode):
            duel.guess("joiner", ["red"])
        self.assertEqual((duel.turn, duel.guesses_left("joiner")), ("joiner", 8))


class NameTest(unittest.TestCase):
    def test_names(self):
        self.assertEqual(parse_name("  Sam  "), "Sam")
        for good in ("x" * 20, "👩‍🚀", "Zoë"):
            self.assertEqual(parse_name(good), good)
        for bad in (None, 7, "", "   ", "x" * 21, "a\nb", "​", "\ud800"):
            with self.subTest(bad=bad), self.assertRaises(InvalidName):
                parse_name(bad)


if __name__ == "__main__":
    unittest.main()
