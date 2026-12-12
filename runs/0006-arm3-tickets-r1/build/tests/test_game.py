import unittest

from codeduel.game import (
    COLOURS,
    IN_PROGRESS,
    LOST,
    WON,
    Feedback,
    Game,
    GameOver,
    InvalidGuess,
    Turn,
    parse_guess,
    random_secret,
    score,
)

SECRET = ("red", "blue", "green", "yellow")
WRONG = ["purple"] * 4


class ScoreTests(unittest.TestCase):
    def test_table(self):
        cases = [
            ("red blue green yellow", "red blue green yellow", 4, 0),
            ("red blue green yellow", "yellow green blue red", 0, 4),
            ("red blue green yellow", "red red red red", 1, 0),
            ("red blue green yellow", "purple purple purple purple", 0, 0),
            ("red red blue green", "red blue red red", 1, 2),
            ("red red blue blue", "blue blue red red", 0, 4),
            ("red blue blue blue", "blue red red red", 0, 2),
        ]
        for secret, guess, exact, partial in cases:
            with self.subTest(secret=secret, guess=guess):
                self.assertEqual(
                    score(tuple(secret.split()), tuple(guess.split())),
                    Feedback(exact, partial),
                )


class ParseGuessTests(unittest.TestCase):
    def test_any_letter_case(self):
        self.assertEqual(parse_guess(["RED", "Blue", "gReEn", "yellow"]), SECRET)

    def test_invalid(self):
        cases = [
            None,
            5,
            True,
            "red blue green yellow",
            "abcd",
            {"red": 1, "blue": 2, "green": 3, "yellow": 4},
            SECRET,
            [],
            ["red"] * 3,
            ["red"] * 5,
            ["red", "red", "red", "pink"],
            ["red", "red", "red", " red"],
            ["red", "red", "red", "red "],
            ["red", "red", "red", ""],
            [1, 2, 3, 4],
            ["red", "red", "red", None],
            [["red"], ["red"], ["red"], ["red"]],
            ["red", "red", "red", {}],
        ]
        for value in cases:
            with self.subTest(value=value):
                game = Game(SECRET)
                with self.assertRaises(InvalidGuess) as caught:
                    game.guess(value)
                self.assertTrue(str(caught.exception))
                self.assertEqual(game.turns, [])
                self.assertEqual(game.guesses_left, 8)


class GameTests(unittest.TestCase):
    def test_new_game(self):
        game = Game(SECRET)
        self.assertEqual(game.status, IN_PROGRESS)
        self.assertEqual(game.max_guesses, 8)
        self.assertEqual(game.guesses_left, 8)

    def test_turn_recorded_and_repeats_use_turns(self):
        game = Game(SECRET)
        for _ in range(2):
            game.guess(["RED"] * 4)
        self.assertEqual(game.turns, [Turn(("red",) * 4, Feedback(1, 0))] * 2)
        self.assertEqual(game.guesses_left, 6)

    def test_win_early(self):
        game = Game(SECRET)
        self.assertEqual(game.guess(list(SECRET)), Feedback(4, 0))
        self.assertEqual(game.status, WON)
        self.assertEqual(game.guesses_left, 7)

    def test_win_on_last_guess(self):
        game = Game(SECRET)
        for _ in range(7):
            game.guess(WRONG)
        game.guess(list(SECRET))
        self.assertEqual(game.status, WON)
        self.assertEqual(game.guesses_left, 0)

    def test_loss(self):
        game = Game(SECRET)
        for _ in range(7):
            game.guess(WRONG)
        self.assertEqual(game.status, IN_PROGRESS)
        game.guess(WRONG)
        self.assertEqual(game.status, LOST)
        self.assertEqual(game.guesses_left, 0)

    def test_game_over(self):
        won = Game(SECRET)
        won.guess(list(SECRET))
        lost = Game(SECRET, max_guesses=1)
        lost.guess(WRONG)
        for game in (won, lost):
            for value in (WRONG, None):
                with self.subTest(status=game.status, value=value):
                    with self.assertRaises(GameOver):
                        game.guess(value)
                    self.assertEqual(len(game.turns), 1)


class RandomSecretTests(unittest.TestCase):
    def test_valid(self):
        for _ in range(100):
            secret = random_secret()
            self.assertEqual(len(secret), 4)
            self.assertTrue(set(secret) <= set(COLOURS))


if __name__ == "__main__":
    unittest.main()
