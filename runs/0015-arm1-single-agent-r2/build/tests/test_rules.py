import unittest

from codeduel import rules


class ScoreTest(unittest.TestCase):
    def check(self, secret, guess, expected):
        self.assertEqual(rules.score(secret.split(), guess.split()), expected)

    def test_scores(self):
        self.check("red blue green yellow", "red blue green yellow", (4, 0))
        self.check("red blue green yellow", "yellow green blue red", (0, 4))
        self.check("red blue green yellow", "orange orange purple purple", (0, 0))

    def test_repeated_colours(self):
        self.check("red blue green yellow", "red red red red", (1, 0))
        self.check("red red blue blue", "blue blue red red", (0, 4))
        self.check("red red blue green", "red blue red red", (1, 2))


class ParseGuessTest(unittest.TestCase):
    def test_any_letter_case(self):
        self.assertEqual(rules.parse_guess(["RED", "Blue", "gReen", "red"]),
                         ("red", "blue", "green", "red"))

    def test_rejects_bad_guesses(self):
        for value in (None, "red", {}, [], ["red"] * 3, ["red"] * 5,
                      ["red", "red", "red", "pink"], ["red", "red", "red", 1],
                      ["red", "red", "red", " red"]):
            with self.subTest(value=value), self.assertRaises(rules.InvalidCode):
                rules.parse_guess(value)


if __name__ == "__main__":
    unittest.main()
