import unittest

from codeduel import rules


class ScoreTest(unittest.TestCase):
    def test_table(self):
        cases = [
            ("red blue green yellow", "red blue green yellow", (4, 0)),
            ("red blue green yellow", "yellow green blue red", (0, 4)),
            ("red blue green yellow", "orange purple orange purple", (0, 0)),
            ("red blue green yellow", "red red red red", (1, 0)),
            ("red red blue blue", "blue blue red red", (0, 4)),
            ("red red blue green", "red blue red red", (1, 2)),
        ]
        for secret, guess, expected in cases:
            with self.subTest(secret=secret, guess=guess):
                self.assertEqual(
                    rules.score(tuple(secret.split()), tuple(guess.split())), expected
                )


class NewSecretTest(unittest.TestCase):
    def test_four_known_colours(self):
        for _ in range(100):
            secret = rules.new_secret()
            self.assertEqual(len(secret), 4)
            self.assertTrue(set(secret) <= set(rules.COLOURS))


class ParseGuessTest(unittest.TestCase):
    def test_any_case_becomes_lower_case(self):
        self.assertEqual(
            rules.parse_guess(["RED", "Blue", "gReEn", "red"]),
            ("red", "blue", "green", "red"),
        )

    def test_wrong_shape(self):
        for value in (None, "red", 4, {}, ("red",) * 4, [], ["red"] * 3, ["red"] * 5):
            with self.subTest(value=value):
                with self.assertRaises(rules.InvalidGuess) as caught:
                    rules.parse_guess(value)
                self.assertEqual(str(caught.exception), "Pick exactly 4 colours.")

    def test_unknown_colour(self):
        for item in ("pink", " red ", "", None, 1, [], {}, "pinK"):
            with self.subTest(item=item):
                with self.assertRaises(rules.InvalidGuess) as caught:
                    rules.parse_guess(["red", "red", "red", item])
                self.assertEqual(
                    str(caught.exception),
                    "Use only these colours: red, blue, green, yellow, orange, purple.",
                )


if __name__ == "__main__":
    unittest.main()
