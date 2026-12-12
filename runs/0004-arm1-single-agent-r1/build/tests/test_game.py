import unittest

from codeduel.game import Game, GameOver, InvalidGuess, score

R, B, G, Y = "red", "blue", "green", "yellow"


class ScoreTest(unittest.TestCase):
    def test_repeated_colours_are_counted_once(self):
        cases = [
            ([R, B, G, Y], [R, B, G, Y], (4, 0)),
            ([R, B, G, Y], [Y, G, B, R], (0, 4)),
            ([R, B, G, Y], [R, R, R, R], (1, 0)),
            ([R, R, B, B], [B, B, R, R], (0, 4)),
            ([R, R, B, G], [R, B, R, R], (1, 2)),
        ]
        for secret, guess, expected in cases:
            self.assertEqual(score(secret, guess), expected, (secret, guess))


class GameTest(unittest.TestCase):
    def test_lost_after_eight_guesses(self):
        game = Game([R, R, R, R])
        for _ in range(8):
            game.guess([B, B, B, B])
        self.assertEqual((game.status, game.guesses_left), ("lost", 0))
        with self.assertRaises(GameOver):
            game.guess([R, R, R, R])

    def test_win_on_last_guess(self):
        game = Game([R, R, R, R])
        for _ in range(7):
            game.guess([B, B, B, B])
        game.guess(["RED", "Red", R, R])
        self.assertEqual(game.status, "won")

    def test_invalid_guess_keeps_the_turn(self):
        game = Game()
        for bad in (None, "red", [R] * 3, [R] * 5, [R, R, R, "pink"], [R, R, R, 1]):
            with self.assertRaises(InvalidGuess):
                game.guess(bad)
        self.assertEqual(game.guesses_left, 8)
