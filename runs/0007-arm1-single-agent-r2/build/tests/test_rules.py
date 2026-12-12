import unittest

from codeduel import rules


class ScoreTest(unittest.TestCase):
    def check(self, secret, guess, expected):
        self.assertEqual(rules.score(secret.split(), guess.split()), expected)

    def test_scores(self):
        self.check("red blue green yellow", "red blue green yellow", (4, 0))
        self.check("red blue green yellow", "yellow green blue red", (0, 4))
        self.check("red blue green yellow", "orange orange purple purple", (0, 0))

    def test_repeated_colours_count_each_peg_once(self):
        self.check("red blue green yellow", "red red red red", (1, 0))
        self.check("red red blue blue", "blue blue red red", (0, 4))
        self.check("red red blue green", "red blue red red", (1, 2))


class ParseGuessTest(unittest.TestCase):
    def test_any_case_becomes_lower_case(self):
        self.assertEqual(
            rules.parse_guess(["RED", "Blue", " green ", "yellow"]),
            ("red", "blue", "green", "yellow"),
        )

    def test_invalid(self):
        for raw in (None, "red", [], ["red"] * 3, ["red"] * 5,
                    ["red", "red", "red", "pink"], ["red", "red", "red", 1]):
            with self.subTest(raw=raw), self.assertRaises(rules.InvalidGuess):
                rules.parse_guess(raw)
