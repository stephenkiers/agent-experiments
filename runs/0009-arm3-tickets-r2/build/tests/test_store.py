import unittest

from codeduel.store import GameStore

SECRET = ("red", "blue", "green", "yellow")


class GameStoreTest(unittest.TestCase):
    def setUp(self):
        self.store = GameStore(new_secret=lambda: SECRET)

    def test_create_and_get(self):
        first = self.store.create()
        second = self.store.create()
        first_id = first.snapshot().id
        self.assertNotEqual(first_id, second.snapshot().id)
        self.assertIs(self.store.get(first_id), first)

    def test_unknown_id(self):
        self.assertIsNone(self.store.get("nope"))

    def test_games_are_independent(self):
        first = self.store.create()
        second = self.store.create()
        first.guess(SECRET)
        self.assertEqual(second.snapshot().turns, ())
        self.assertIsNone(second.snapshot().secret)

    def test_default_secret(self):
        game = GameStore().create()
        self.assertEqual(game.snapshot().guesses_left, 8)


if __name__ == "__main__":
    unittest.main()
