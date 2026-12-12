import unittest

from codeduel.game import Game, GameFinished
from codeduel.rules import InvalidGuess

SECRET = ["red", "blue", "green", "yellow"]
WRONG = ["orange"] * 4


class GameTest(unittest.TestCase):
    def setUp(self):
        self.game = Game("g", SECRET, 8)

    def test_win(self):
        self.assertEqual(self.game.make_guess(SECRET), (4, 0))
        self.assertEqual((self.game.status, self.game.guesses_left), ("won", 7))

    def test_loss(self):
        for _ in range(8):
            self.game.make_guess(WRONG)
        self.assertEqual((self.game.status, self.game.guesses_left), ("lost", 0))

    def test_win_on_last_guess(self):
        for _ in range(7):
            self.game.make_guess(WRONG)
        self.game.make_guess(SECRET)
        self.assertEqual(self.game.status, "won")

    def test_no_guess_after_end(self):
        self.game.make_guess(SECRET)
        with self.assertRaises(GameFinished):
            self.game.make_guess(SECRET)

    def test_invalid_guess_keeps_turn(self):
        with self.assertRaises(InvalidGuess):
            self.game.make_guess(["pink"] * 4)
        self.assertEqual(self.game.guesses_left, 8)

    def test_repeated_guess_counts(self):
        self.game.make_guess(WRONG)
        self.game.make_guess(WRONG)
        self.assertEqual(self.game.guesses_left, 6)
