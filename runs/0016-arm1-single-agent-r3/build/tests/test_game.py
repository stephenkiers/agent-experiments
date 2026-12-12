import unittest

from codeduel.game import Game, GameFinished, InvalidCode, score

SECRET = ["red", "red", "blue", "green"]
WRONG = ["purple"] * 4


class ScoreTest(unittest.TestCase):
    def test_repeated_colours(self):
        cases = [
            (SECRET, (4, 0)),
            (["red", "red", "red", "red"], (2, 0)),
            (["blue", "green", "red", "red"], (0, 4)),
            (["red", "blue", "red", "red"], (1, 2)),
            (WRONG, (0, 0)),
        ]
        for guess, (exact, partial) in cases:
            with self.subTest(guess=guess):
                self.assertEqual(score(SECRET, guess), {"exact": exact, "partial": partial})


class GameTest(unittest.TestCase):
    def test_lost_after_eight_guesses(self):
        game = Game(SECRET)
        for _ in range(8):
            game.guess(WRONG)
        self.assertEqual((game.status, game.guesses_left), ("lost", 0))
        with self.assertRaises(GameFinished):
            game.guess(SECRET)

    def test_win_on_last_guess(self):
        game = Game(SECRET)
        for _ in range(7):
            game.guess(WRONG)
        game.guess(SECRET)
        self.assertEqual(game.status, "won")

    def test_any_letter_case(self):
        game = Game(SECRET)
        game.guess(["RED", "Red", "bLuE", "green"])
        self.assertEqual(game.guesses[0]["guess"], SECRET)

    def test_invalid_guess_keeps_turn(self):
        game = Game(SECRET)
        for bad in (None, "red", [], ["red"] * 5, ["pink"] * 4, [1, 2, 3, 4], [" red"] * 4):
            with self.subTest(bad=bad), self.assertRaises(InvalidCode):
                game.guess(bad)
        self.assertEqual(game.guesses_left, 8)


if __name__ == "__main__":
    unittest.main()
