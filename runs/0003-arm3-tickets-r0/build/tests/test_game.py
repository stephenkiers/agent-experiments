import unittest

from codeduel.game import Game, GameFinished
from codeduel.rules import InvalidGuess

SECRET = ("red", "blue", "green", "yellow")
RIGHT = list(SECRET)
WRONG = ["orange"] * 4


def new_game():
    return Game("g1", SECRET)


class GameTest(unittest.TestCase):
    def test_new_game(self):
        game = new_game()
        self.assertEqual(game.status, "in_progress")
        self.assertEqual(game.guesses_left, 8)
        self.assertFalse(game.finished)
        self.assertEqual(game.turns, [])

    def test_turn_is_stored_in_lower_case(self):
        game = new_game()
        turn = game.submit(["RED", "Red", "red", "red"])
        self.assertEqual(turn.guess, ("red",) * 4)
        self.assertEqual(turn.feedback, (1, 0))
        self.assertEqual(game.turns, [turn])

    def test_repeating_a_guess_uses_a_guess(self):
        game = new_game()
        game.submit(WRONG)
        game.submit(WRONG)
        self.assertEqual(game.guesses_left, 6)

    def test_invalid_guess_keeps_the_turn(self):
        game = new_game()
        for value in (None, "red", {}, ["red"] * 3, ["pink"] * 4, [1, 2, 3, 4]):
            with self.subTest(value=value):
                with self.assertRaises(InvalidGuess):
                    game.submit(value)
                self.assertEqual(game.guesses_left, 8)
                self.assertEqual(game.turns, [])

    def assert_finished(self, game, status):
        self.assertEqual(game.status, status)
        self.assertTrue(game.finished)
        for value in (WRONG, None):
            with self.assertRaises(GameFinished):
                game.submit(value)

    def test_win_on_first_guess(self):
        game = new_game()
        game.submit(RIGHT)
        self.assertEqual(game.guesses_left, 7)
        self.assert_finished(game, "won")

    def test_win_on_eighth_guess(self):
        game = new_game()
        for _ in range(7):
            game.submit(WRONG)
        game.submit(RIGHT)
        self.assertEqual(game.guesses_left, 0)
        self.assert_finished(game, "won")

    def test_loss_after_eight_wrong_guesses(self):
        game = new_game()
        for _ in range(8):
            game.submit(WRONG)
        self.assert_finished(game, "lost")


if __name__ == "__main__":
    unittest.main()
