import unittest

from codeduel import rules


def pegs(text):
    names = {c[0]: c for c in rules.COLOURS}
    return [names[letter] for letter in text]


class ScoreTest(unittest.TestCase):
    def test_score_including_repeated_colours(self):
        cases = [
            ("rbgy", "rbgy", (4, 0)),
            ("rbgy", "ygbr", (0, 4)),
            ("rbgy", "oopp", (0, 0)),
            ("rbgy", "rrrr", (1, 0)),
            ("rrbb", "bbrr", (0, 4)),
            ("rrbg", "brrr", (1, 2)),
            ("rbbb", "brrr", (0, 2)),
        ]
        for secret, guess, expected in cases:
            with self.subTest(secret=secret, guess=guess):
                self.assertEqual(rules.score(pegs(secret), pegs(guess)), expected)


class ParseGuessTest(unittest.TestCase):
    def test_case_and_spaces_are_ignored(self):
        self.assertEqual(
            rules.parse_guess(["RED", " Blue ", "green", "yElLoW"]),
            ["red", "blue", "green", "yellow"],
        )

    def test_invalid_guesses(self):
        for raw in (None, "rbgy", [], ["red"] * 3, ["red"] * 5,
                    ["red", "red", "red", "pink"], ["red", "red", "red", 1]):
            with self.subTest(raw=raw), self.assertRaises(rules.InvalidGuess):
                rules.parse_guess(raw)
