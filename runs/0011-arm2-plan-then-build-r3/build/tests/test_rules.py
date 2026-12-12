import unittest

from codeduel import rules

NAMES = {"R": "red", "B": "blue", "G": "green", "Y": "yellow"}


def code(letters):
    return tuple(NAMES[letter] for letter in letters)


class ScoreTest(unittest.TestCase):
    def test_cases(self):
        for secret, guess, expected in [
            ("RBGY", "RBGY", (4, 0)),
            ("RBGY", "YGBR", (0, 4)),
            ("RRBG", "RBRR", (1, 2)),
            ("RBBB", "BRRR", (0, 2)),
            ("RBBG", "BBBB", (2, 0)),
        ]:
            with self.subTest(secret=secret, guess=guess):
                self.assertEqual(rules.score(code(secret), code(guess)), expected)


class ParseGuessTest(unittest.TestCase):
    def test_any_letter_case(self):
        self.assertEqual(rules.parse_guess(["RED", "Blue", "gReen", "yellow"]), code("RBGY"))

    def test_invalid(self):
        for value in [
            [" red", "blue", "green", "yellow"],
            ["red", "blue", "green"],
            ["red"] * 5,
            ["red", "blue", "green", "pink"],
            ["red", "blue", "green", 1],
            ["red", "blue", "green", None],
            "red",
            None,
            {},
        ]:
            with self.subTest(value=value), self.assertRaises(rules.InvalidGuess):
                rules.parse_guess(value)


class ParseCodeTest(unittest.TestCase):
    def test_noun_in_message(self):
        with self.assertRaisesRegex(rules.InvalidGuess, "secret code"):
            rules.parse_code(["red"], "secret code")


class SecretTest(unittest.TestCase):
    def test_shape(self):
        secret = rules.new_secret()
        self.assertEqual(len(secret), 4)
        self.assertTrue(set(secret) <= set(rules.COLOURS))
