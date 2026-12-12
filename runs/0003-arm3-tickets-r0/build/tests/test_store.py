import unittest

from codeduel.store import GameNotFound, GameStore

SECRET = ("red", "blue", "green", "yellow")


class GameStoreTest(unittest.TestCase):
    def setUp(self):
        self.store = GameStore(new_secret=lambda: SECRET)

    def test_create_then_open(self):
        game = self.store.create()
        self.assertEqual(game.secret, SECRET)
        self.assertRegex(game.id, r"\A[0-9a-f]{32}\Z")
        with self.store.open(game.id) as opened:
            self.assertIs(opened, game)

    def test_ids_differ(self):
        self.assertNotEqual(self.store.create().id, self.store.create().id)

    def test_unknown_game(self):
        with self.assertRaises(GameNotFound):
            with self.store.open("nope"):
                pass
        self.store.create()  # the lock was released

    def test_lock_held_in_block_and_released_on_error(self):
        game = self.store.create()
        with self.assertRaises(RuntimeError):
            with self.store.open(game.id):
                self.assertTrue(self.store._lock.locked())
                raise RuntimeError
        self.assertFalse(self.store._lock.locked())


if __name__ == "__main__":
    unittest.main()
