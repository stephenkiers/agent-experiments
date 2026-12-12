import unittest

from codeduel.duel import Duel, DuelConflict
from codeduel.players import Player

HIT, MISS = ["red"] * 4, ["blue"] * 4


class DuelRulesTest(unittest.TestCase):
    def setUp(self):
        self.duel = Duel(Player("host", "Hana"))
        self.duel.join(Player("joiner", "Jo"))
        self.duel.set_secret("host", HIT)
        self.duel.set_secret("joiner", HIT)

    def round(self, joiner, host):
        self.duel.guess("joiner", joiner)
        self.duel.guess("host", host)

    def result(self):
        return self.duel.status, self.duel.winner, self.duel.draw

    def test_joiner_goes_first(self):
        self.assertEqual(self.duel.turn, "joiner")
        with self.assertRaises(DuelConflict):
            self.duel.guess("host", HIT)

    def test_host_gets_a_reply(self):
        self.duel.guess("joiner", HIT)
        self.assertEqual((self.result(), self.duel.turn), (("in_progress", None, False), "host"))
        self.duel.guess("host", MISS)
        self.assertEqual(self.result(), ("finished", "joiner", False))
        self.assertIsNone(self.duel.turn)

    def test_host_wins(self):
        self.round(MISS, HIT)
        self.assertEqual(self.result(), ("finished", "host", False))

    def test_both_crack_in_one_round(self):
        self.round(HIT, HIT)
        self.assertEqual(self.result(), ("finished", None, True))

    def test_nobody_cracks(self):
        for _ in range(7):
            self.round(MISS, MISS)
        self.assertEqual(self.result(), ("in_progress", None, False))
        self.round(MISS, MISS)
        self.assertEqual(self.result(), ("finished", None, True))

    def test_crack_on_last_guess_wins(self):
        for _ in range(7):
            self.round(MISS, MISS)
        self.round(MISS, HIT)
        self.assertEqual(self.result(), ("finished", "host", False))


if __name__ == "__main__":
    unittest.main()
