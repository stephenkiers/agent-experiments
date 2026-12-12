import unittest

from codeduel import rules

LETTERS = dict(zip("RBGYOP", rules.COLOURS))


def code(letters):
    return tuple(LETTERS[letter] for letter in letters.split())


class ScoreTest(unittest.TestCase):
    def test_score(self):
        cases = [
            ("R B G Y", "R B G Y", 4, 0),
            ("R B G Y", "Y G B R", 0, 4),
            ("R B G Y", "O O P P", 0, 0),
            ("R B G Y", "R R R R", 1, 0),
            ("R R B B", "B B R R", 0, 4),
            ("R R B G", "R B R R", 1, 2),
            ("R B G Y", "O R R O", 0, 1),
        ]
        for secret, guess, exact, partial in cases:
            with self.subTest(secret=secret, guess=guess):
                self.assertEqual(rules.score(code(secret), code(guess)), (exact, partial))


class ParseGuessTest(unittest.TestCase):
    def test_valid(self):
        cases = [
            (["red", "blue", "green", "yellow"], ("red", "blue", "green", "yellow")),
            (["Red", "BLUE", "gReEn", "orange"], ("red", "blue", "green", "orange")),
            (["purple"] * 4, ("purple",) * 4),
        ]
        for value, expected in cases:
            with self.subTest(value=value):
                self.assertEqual(rules.parse_guess(value), expected)

    def test_invalid(self):
        cases = [
            None,
            "red",
            5,
            {"red": 1, "blue": 2, "green": 3, "yellow": 4},
            ("red", "red", "red", "red"),
            [],
            ["red"] * 3,
            ["red"] * 5,
            ["red", "red", "red", 1],
            ["red", "red", "red", None],
            ["red", "red", "red", ["red"]],
            ["red", "red", "red", "pink"],
            ["red", "red", "red", " red "],
        ]
        for value in cases:
            with self.subTest(value=value):
                with self.assertRaises(rules.InvalidGuess):
                    rules.parse_guess(value)


class MakeSecretTest(unittest.TestCase):
    def test_length_and_colours(self):
        for _ in range(100):
            secret = rules.make_secret()
            self.assertEqual(len(secret), rules.CODE_LENGTH)
            self.assertLessEqual(set(secret), set(rules.COLOURS))


if __name__ == "__main__":
    unittest.main()
