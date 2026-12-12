import unittest

from codeduel import games, rules


def pegs(text):
    return text.split()


class ScoreTest(unittest.TestCase):
    def check(self, secret, guess, exact, partial):
        self.assertEqual(rules.score(pegs(secret), pegs(guess)),
                         {"exact": exact, "partial": partial})

    def test_scores(self):
        self.check("red blue green yellow", "red blue green yellow", 4, 0)
        self.check("red blue green yellow", "yellow green blue red", 0, 4)
        self.check("red blue green yellow", "orange orange purple purple", 0, 0)

    def test_repeats_are_not_counted_twice(self):
        self.check("red blue green yellow", "red red red red", 1, 0)
        self.check("red red blue blue", "blue blue red red", 0, 4)
        self.check("red red blue green", "red blue red red", 1, 2)


class GameTest(unittest.TestCase):
    def setUp(self):
        self.game = games.Game(pegs("red red red red"))

    def test_lost_after_eight_guesses(self):
        for _ in range(8):
            self.assertNotIn("secret", self.game.state())
            self.game.guess(pegs("blue blue blue blue"))
        self.assertEqual(self.game.status, games.LOST)
        self.assertIn("secret", self.game.state())
        with self.assertRaises(games.GameOver):
            self.game.guess(pegs("red red red red"))

    def test_win_on_last_guess(self):
        for _ in range(7):
            self.game.guess(pegs("blue blue blue blue"))
        self.game.guess(pegs("RED Red red rEd"))
        self.assertEqual(self.game.status, games.WON)

    def test_invalid_guess_keeps_the_turn(self):
        for bad in (None, "red", [], pegs("red red red"), pegs("red red red pink"),
                    [1, 2, 3, 4], [" red", "red", "red", "red"]):
            with self.assertRaises(rules.InvalidCode):
                self.game.guess(bad)
        self.assertEqual(self.game.guesses_left, 8)


if __name__ == "__main__":
    unittest.main()
