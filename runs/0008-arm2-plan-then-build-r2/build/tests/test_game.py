import threading
import unittest

from codeduel.game import Game, GameFinished
from codeduel.rules import InvalidGuess

SECRET = ("red", "blue", "green", "yellow")
RIGHT = list(SECRET)
WRONG = ["purple"] * 4


class GameTests(unittest.TestCase):
    def setUp(self):
        self.game = Game("g", SECRET)

    def test_win(self):
        state = self.game.make_guess(RIGHT)
        self.assertEqual((state.status, state.guesses_left), ("won", 7))

    def test_win_on_last_guess(self):
        for _ in range(7):
            self.game.make_guess(WRONG)
        state = self.game.make_guess(RIGHT)
        self.assertEqual((state.status, state.guesses_left), ("won", 0))

    def test_loss_after_eight(self):
        for _ in range(7):
            self.assertEqual(self.game.make_guess(WRONG).status, "in_progress")
        state = self.game.make_guess(WRONG)
        self.assertEqual((state.status, state.guesses_left), ("lost", 0))

    def test_guess_after_finishing(self):
        self.game.make_guess(RIGHT)
        with self.assertRaises(GameFinished):
            self.game.make_guess(RIGHT)
        self.assertEqual(len(self.game.state().guesses), 1)

    def test_invalid_guess_uses_no_turn(self):
        with self.assertRaises(InvalidGuess):
            self.game.make_guess(["pink"] * 4)
        self.assertEqual(self.game.state().guesses_left, 8)

    def test_concurrent_guesses_never_exceed_the_limit(self):
        start = threading.Barrier(50)
        refused = []

        def play():
            start.wait()
            try:
                self.game.make_guess(WRONG)
            except GameFinished:
                refused.append(True)

        threads = [threading.Thread(target=play) for _ in range(50)]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join()
        self.assertEqual(len(self.game.state().guesses), 8)
        self.assertEqual(len(refused), 42)


if __name__ == "__main__":
    unittest.main()
