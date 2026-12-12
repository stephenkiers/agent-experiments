import threading
import unittest

from codeduel.game import GameFinished
from codeduel.store import GameStore, UnknownGame

WRONG = ["orange"] * 4


class StoreTest(unittest.TestCase):
    def setUp(self):
        self.store = GameStore(lambda: ("red",) * 4)

    def test_unknown_id(self):
        with self.assertRaises(UnknownGame):
            with self.store.locked("nope"):
                pass

    def test_games_are_separate(self):
        first, second = self.store.create(), self.store.create()
        self.assertNotEqual(first.id, second.id)
        with self.store.locked(first.id) as game:
            game.submit(WRONG)
        with self.store.locked(second.id) as game:
            self.assertEqual(game.guesses_left, 8)

    def test_concurrent_guesses_never_exceed_the_limit(self):
        game_id = self.store.create().id

        def play():
            try:
                with self.store.locked(game_id) as game:
                    game.submit(WRONG)
            except GameFinished:
                pass

        threads = [threading.Thread(target=play) for _ in range(50)]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join()
        with self.store.locked(game_id) as game:
            self.assertEqual(len(game.records), 8)
