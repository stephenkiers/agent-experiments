import unittest

from codeduel import rules


def code(text):
    return tuple(text.split())


class ParseGuessTest(unittest.TestCase):
    def assert_invalid(self, raw, message):
        with self.assertRaises(rules.InvalidGuess) as caught:
            rules.parse_guess(raw)
        self.assertEqual(str(caught.exception), message)

    def test_any_case_is_lowered(self):
        self.assertEqual(rules.parse_guess(["Red", "BLUE", "gReEn", "yellow"]),
                         code("red blue green yellow"))

    def test_repeats_allowed(self):
        self.assertEqual(rules.parse_guess(["red"] * 4), ("red",) * 4)

    def test_wrong_shape(self):
        for raw in (None, 4, 1.5, True, "red", "blue", {}, [], ["red"] * 3,
                    ["red"] * 5, {"a": 1, "b": 2, "c": 3, "d": 4}):
            with self.subTest(raw=raw):
                self.assert_invalid(raw, "Pick exactly 4 colours.")

    def test_bad_item(self):
        for item in ("pink", "", " red", "red ", None, 1, True, ["red"],
                     {"red": 1}, "pinK"):
            with self.subTest(item=item):
                self.assert_invalid(
                    ["red", "red", "red", item],
                    "Use only these colours: "
                    "red, blue, green, yellow, orange, purple.")


class ScoreTest(unittest.TestCase):
    def test_scores(self):
        cases = [
            ("red blue green yellow", "red blue green yellow", 4, 0),
            ("red blue green yellow", "yellow green blue red", 0, 4),
            ("red red blue green", "red blue red red", 1, 2),
            ("red red red red", "red blue blue blue", 1, 0),
            ("red blue blue blue", "blue red red red", 0, 2),
            ("red red blue blue", "blue blue red red", 0, 4),
            ("red green blue yellow", "purple purple purple purple", 0, 0),
        ]
        for secret, guess, exact, partial in cases:
            with self.subTest(secret=secret, guess=guess):
                self.assertEqual(rules.score(code(secret), code(guess)),
                                 (exact, partial))


class RandomSecretTest(unittest.TestCase):
    def test_shape(self):
        for _ in range(100):
            secret = rules.random_secret()
            self.assertIsInstance(secret, tuple)
            self.assertEqual(len(secret), rules.CODE_LENGTH)
            self.assertTrue(set(secret) <= set(rules.COLOURS))


if __name__ == "__main__":
    unittest.main()
