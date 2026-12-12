import unittest

from codeduel.game import Game, GameFinished
from codeduel.rules import InvalidGuess

SECRET = ["red", "blue", "green", "yellow"]
WRONG = ["orange"] * 4


class GameTest(unittest.TestCase):
    def setUp(self):
        self.game = Game("g", SECRET)

    def test_win_early_then_no_more_guesses(self):
        self.game.submit(SECRET)
        self.assertEqual((self.game.status, self.game.guesses_left), ("won", 7))
        with self.assertRaises(GameFinished):
            self.game.submit(SECRET)

    def test_win_on_last_guess(self):
        for _ in range(7):
            self.game.submit(WRONG)
        self.game.submit(SECRET)
        self.assertEqual((self.game.status, self.game.guesses_left), ("won", 0))

    def test_loss_after_eight_repeated_guesses(self):
        for _ in range(8):
            self.assertEqual(self.game.status, "in_progress")
            self.game.submit(WRONG)
        self.assertEqual((self.game.status, self.game.guesses_left), ("lost", 0))
        with self.assertRaises(GameFinished):
            self.game.submit(WRONG)

    def test_invalid_guess_keeps_the_turn(self):
        with self.assertRaises(InvalidGuess):
            self.game.submit(["pink"] * 4)
        self.assertEqual(self.game.guesses_left, 8)
