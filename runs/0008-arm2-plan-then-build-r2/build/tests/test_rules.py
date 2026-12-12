import unittest

from codeduel import rules

SECRET = ("red", "blue", "green", "yellow")


class ScoreTests(unittest.TestCase):
    def test_all_exact(self):
        self.assertEqual(rules.score(SECRET, SECRET), (4, 0))

    def test_all_partial(self):
        self.assertEqual(rules.score(SECRET, ("yellow", "green", "blue", "red")), (0, 4))

    def test_no_match(self):
        self.assertEqual(rules.score(("red",) * 4, ("blue",) * 4), (0, 0))

    def test_repeats_in_secret_only(self):
        secret = ("red", "red", "blue", "blue")
        self.assertEqual(rules.score(secret, ("green", "yellow", "red", "orange")), (0, 1))

    def test_repeats_in_guess_only(self):
        self.assertEqual(rules.score(SECRET, ("red", "red", "red", "red")), (1, 0))

    def test_repeats_in_both(self):
        secret = ("red", "red", "blue", "green")
        self.assertEqual(rules.score(secret, ("red", "blue", "red", "red")), (1, 2))

    def test_new_secret_is_valid(self):
        secret = rules.new_secret()
        self.assertEqual(rules.parse_guess(list(secret)), secret)


class ParseGuessTests(unittest.TestCase):
    def test_any_letter_case(self):
        self.assertEqual(rules.parse_guess(["RED", "Blue", "gReEn", "yellow"]), SECRET)

    def test_invalid_guesses(self):
        invalid = [
            None, "red", 4, {}, [],
            ["red"] * 3, ["red"] * 5,
            ["red", "blue", "green", "pink"],
            ["red", "blue", "green", " red "],
            ["red", "blue", "green", 1],
            ["red", "blue", "green", None],
            ["red", "blue", "green", ["red"]],
        ]
        for value in invalid:
            with self.subTest(value=value), self.assertRaises(rules.InvalidGuess):
                rules.parse_guess(value)


if __name__ == "__main__":
    unittest.main()
