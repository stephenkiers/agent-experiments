import unittest

from codeduel import game

SECRET = ("red", "blue", "green", "yellow")
WRONG = ("purple",) * 4


class GameTest(unittest.TestCase):
    def setUp(self):
        self.game = game.Game("g1", SECRET)

    def assert_finished(self):
        history = list(self.game.history)
        status, left = self.game.status, self.game.guesses_left
        for guess in (WRONG, SECRET):
            with self.assertRaises(game.GameFinished):
                self.game.add_guess(guess)
        self.assertEqual(self.game.history, history)
        self.assertEqual((self.game.status, self.game.guesses_left),
                         (status, left))

    def test_new_game(self):
        self.assertEqual(
            (self.game.id, self.game.secret, self.game.max_guesses),
            ("g1", SECRET, 8))
        self.assertEqual(self.game.history, [])
        self.assertEqual(self.game.status, game.IN_PROGRESS)
        self.assertEqual(self.game.guesses_left, 8)

    def test_repeated_guess_uses_two_turns(self):
        self.game.add_guess(WRONG)
        self.game.add_guess(WRONG)
        self.assertEqual(self.game.history, [(WRONG, (0, 0))] * 2)
        self.assertEqual(self.game.guesses_left, 6)

    def test_win_on_first_guess(self):
        self.assertEqual(self.game.add_guess(SECRET), (4, 0))
        self.assertEqual(self.game.status, game.WON)
        self.assertEqual(self.game.guesses_left, 7)
        self.assert_finished()

    def test_win_on_last_guess(self):
        for _ in range(7):
            self.game.add_guess(WRONG)
        self.assertEqual(self.game.status, game.IN_PROGRESS)
        self.game.add_guess(SECRET)
        self.assertEqual(self.game.status, game.WON)
        self.assertEqual(self.game.guesses_left, 0)
        self.assert_finished()

    def test_loss_after_eight(self):
        for _ in range(8):
            self.game.add_guess(WRONG)
        self.assertEqual(self.game.status, game.LOST)
        self.assertEqual(self.game.guesses_left, 0)
        self.assert_finished()


if __name__ == "__main__":
    unittest.main()
