import unittest

from codeduel.duel import Conflict, Duel, NotAPlayer
from codeduel.players import Player
from codeduel.rules import InvalidGuess

ANN, BEN, CAT = Player("a", "Ann"), Player("b", "Ben"), Player("c", "Cat")
ANN_SECRET = ["red", "red", "blue", "blue"]
BEN_SECRET = ["green", "green", "yellow", "yellow"]
MISS = ["orange"] * 4


class DuelTest(unittest.TestCase):
    def setUp(self):
        self.duel = Duel("d", ANN)

    def start(self):
        self.duel.join(BEN)
        self.duel.set_secret(ANN, ANN_SECRET)
        self.duel.set_secret(BEN, BEN_SECRET)

    def play_round(self, ben=MISS, ann=MISS):
        self.duel.guess(BEN, ben)
        self.duel.guess(ANN, ann)

    def result(self):
        return self.duel.status, self.duel.winner, self.duel.draw, self.duel.turn

    def test_statuses_and_first_turn(self):
        self.assertEqual(self.duel.status, "waiting")
        self.duel.join(BEN)
        self.assertEqual(self.duel.status, "setup")
        self.duel.set_secret(ANN, ANN_SECRET)
        self.assertEqual((self.duel.status, self.duel.turn), ("setup", None))
        self.duel.set_secret(BEN, BEN_SECRET)
        self.assertEqual(self.result(), ("in_progress", None, False, BEN))

    def test_conflicts(self):
        with self.assertRaises(Conflict):
            self.duel.join(ANN)
        with self.assertRaises(Conflict):
            self.duel.set_secret(ANN, ANN_SECRET)
        with self.assertRaises(Conflict):
            self.duel.guess(ANN, MISS)
        self.duel.join(BEN)
        for player in (BEN, CAT):
            with self.assertRaises(Conflict):
                self.duel.join(player)
        self.duel.set_secret(ANN, ANN_SECRET)
        with self.assertRaises(Conflict):
            self.duel.set_secret(ANN, BEN_SECRET)
        self.duel.set_secret(BEN, BEN_SECRET)
        with self.assertRaises(Conflict):
            self.duel.guess(ANN, MISS)
        with self.assertRaises(NotAPlayer):
            self.duel.guess(CAT, MISS)

    def test_rejected_input_changes_nothing(self):
        self.duel.join(BEN)
        with self.assertRaisesRegex(InvalidGuess, "secret"):
            self.duel.set_secret(ANN, ["red"])
        self.assertIsNone(self.duel.seat_of(ANN).secret)
        self.duel.set_secret(ANN, ANN_SECRET)
        self.duel.set_secret(BEN, BEN_SECRET)
        with self.assertRaises(InvalidGuess):
            self.duel.guess(BEN, ["pink"] * 4)
        self.assertEqual((self.duel.turn, self.duel.guesses_left(BEN)), (BEN, 8))

    def test_joiner_cracks_and_host_misses(self):
        self.start()
        self.duel.guess(BEN, ANN_SECRET)
        self.assertEqual(self.result(), ("in_progress", None, False, ANN))
        self.duel.guess(ANN, MISS)
        self.assertEqual(self.result(), ("finished", BEN, False, None))
        with self.assertRaises(Conflict):
            self.duel.guess(BEN, MISS)

    def test_both_crack_in_one_round(self):
        self.start()
        self.play_round(ben=ANN_SECRET, ann=BEN_SECRET)
        self.assertEqual(self.result(), ("finished", None, True, None))

    def test_host_cracks(self):
        self.start()
        self.play_round(ann=BEN_SECRET)
        self.assertEqual(self.result(), ("finished", ANN, False, None))

    def test_nobody_cracks(self):
        self.start()
        for _ in range(8):
            self.assertEqual(self.duel.status, "in_progress")
            self.play_round()
        self.assertEqual(self.result(), ("finished", None, True, None))

    def test_joiner_cracks_on_the_last_guess(self):
        self.start()
        for _ in range(7):
            self.play_round()
        self.duel.guess(BEN, ANN_SECRET)
        self.assertEqual((self.duel.turn, self.duel.guesses_left(ANN)), (ANN, 1))
        self.duel.guess(ANN, MISS)
        self.assertEqual(self.result(), ("finished", BEN, False, None))
