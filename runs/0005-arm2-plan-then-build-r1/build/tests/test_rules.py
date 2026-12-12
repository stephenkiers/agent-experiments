import unittest

from codeduel import rules

SECRET = ("red", "blue", "green", "yellow")


class ScoreTest(unittest.TestCase):
    def test_all_exact_all_partial_and_none(self):
        self.assertEqual(rules.score(SECRET, SECRET), (4, 0))
        self.assertEqual(rules.score(SECRET, SECRET[::-1]), (0, 4))
        self.assertEqual(rules.score(SECRET, ("orange", "purple") * 2), (0, 0))

    def test_repeats(self):
        secret = ("red", "red", "blue", "green")
        guess = ("red", "blue", "red", "red")
        self.assertEqual(rules.score(secret, guess), (1, 2))


class ParseTest(unittest.TestCase):
    def test_any_case_becomes_lower_case(self):
        self.assertEqual(rules.parse_code(["RED", "Blue", "gReen", "yellow"]), SECRET)

    def test_rejected(self):
        good = list(SECRET)
        for value in (good[:3], good + ["red"], good[:3] + ["pink"], good[:3] + [1],
                      good[:3] + [" red "], "red", None, tuple(good), {}):
            with self.subTest(value=value), self.assertRaises(rules.InvalidGuess):
                rules.parse_code(value)

    def test_generated_secret_is_valid(self):
        for _ in range(100):
            secret = rules.generate_secret()
            self.assertEqual(rules.parse_code(list(secret)), secret)
