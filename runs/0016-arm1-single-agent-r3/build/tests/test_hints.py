import unittest

from codeduel.game import HARD, NORMAL, Game, GameFinished, HintRefused
from codeduel.service import GameService, UnknownGame
from codeduel.store import Store

SECRET = ["red", "blue", "green", "yellow"]
MISS = ["purple"] * 4


class HintTest(unittest.TestCase):
    def test_two_hints_each_costing_a_guess(self):
        game = Game(SECRET)
        game.guess(["red", "purple", "purple", "purple"])
        self.assertEqual(game.hint(), {"position": 1, "colour": "blue"})
        self.assertEqual(game.hint(), {"position": 2, "colour": "green"})
        self.assertEqual((game.guesses_left, len(game.guesses)), (5, 1))
        with self.assertRaises(HintRefused):
            game.hint()
        self.assertEqual(game.guesses_left, 5)

    def test_last_guess_is_kept(self):
        for rules in (NORMAL, HARD):
            game = Game(["red"] * rules.code_length, rules)
            miss = ["blue"] * rules.code_length
            for _ in range(rules.max_guesses - 2):
                game.guess(miss)
            game.hint()
            with self.assertRaises(HintRefused):
                game.hint()
            game.guess(miss)
            self.assertEqual(game.status, "lost")
            with self.assertRaises(GameFinished):
                game.hint()

    def test_saved_and_older_data(self):
        store = Store()
        service = GameService(store, lambda rules: SECRET)
        game_id = service.create()["id"]
        result = service.hint(game_id)
        self.assertEqual(
            result,
            {"position": 0, "colour": "red", "guessesLeft": 7, "status": "in_progress"},
        )
        self.assertEqual(GameService(store).get(game_id), service.get(game_id))
        old = Game(SECRET).to_data()
        del old["hints"]
        self.assertEqual(Game.from_data(old).hints, [])
        with self.assertRaises(UnknownGame):
            service.hint("nope")


if __name__ == "__main__":
    unittest.main()
