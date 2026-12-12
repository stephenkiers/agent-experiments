import unittest

from codeduel import duels
from codeduel.players import Player

HOST = Player("h", "Ada")
JOINER = Player("j", "Bo")
HOST_SECRET = ["red", "red", "red", "red"]
JOINER_SECRET = ["blue", "blue", "blue", "blue"]
MISS = ["green", "green", "green", "green"]


class DuelTest(unittest.TestCase):
    def setUp(self):
        self.duel = duels.Duel(HOST)
        self.duel.join(JOINER)
        self.duel.set_secret(HOST, HOST_SECRET)
        self.duel.set_secret(JOINER, JOINER_SECRET)

    def round(self, joiner_guess, host_guess):
        self.duel.guess(JOINER, joiner_guess)
        self.duel.guess(HOST, host_guess)

    def check_finished(self, winner, draw):
        state = self.duel.state()
        self.assertEqual((state["status"], state["turn"], state["winner"], state["draw"]),
                         ("finished", None, winner, draw))
        self.assertEqual(state["secrets"], {"h": HOST_SECRET, "j": JOINER_SECRET})
        with self.assertRaises(duels.Conflict):
            self.duel.guess(JOINER, MISS)

    def test_joiner_wins_after_host_has_answered(self):
        result = self.duel.guess(JOINER, HOST_SECRET)
        self.assertEqual((result["status"], result["turn"]), ("in_progress", "h"))
        self.assertNotIn("secrets", self.duel.state())
        self.duel.guess(HOST, MISS)
        self.check_finished("j", False)

    def test_host_wins(self):
        self.round(MISS, JOINER_SECRET)
        self.check_finished("h", False)

    def test_both_crack_in_one_round(self):
        self.round(HOST_SECRET, JOINER_SECRET)
        self.check_finished(None, True)

    def test_nobody_cracks(self):
        for _ in range(8):
            self.assertEqual(self.duel.status, duels.IN_PROGRESS)
            self.round(MISS, MISS)
        self.check_finished(None, True)

    def test_win_on_last_guess(self):
        for _ in range(7):
            self.round(MISS, MISS)
        self.round(HOST_SECRET, MISS)
        self.check_finished("j", False)

    def test_turns(self):
        with self.assertRaises(duels.Conflict):
            self.duel.guess(HOST, MISS)
        with self.assertRaises(duels.NotYourDuel):
            self.duel.guess(Player("x", "Cy"), MISS)


if __name__ == "__main__":
    unittest.main()
