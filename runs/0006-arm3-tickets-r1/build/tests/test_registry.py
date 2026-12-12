import threading
import unittest

from codeduel.game import GameOver, InvalidGuess
from codeduel.registry import GameRegistry, UnknownGame

SECRET = ("red", "blue", "green", "yellow")
WRONG = ["purple"] * 4


class RegistryTest(unittest.TestCase):
    def setUp(self):
        self.registry = GameRegistry(secret_factory=lambda: SECRET)

    def test_new_game(self):
        state = self.registry.create()
        self.assertEqual(state.status, "in_progress")
        self.assertEqual((state.max_guesses, state.guesses_left), (8, 8))
        self.assertEqual(state.turns, ())
        self.assertIsNone(state.secret)
        self.assertEqual(self.registry.get(state.id), state)

    def test_secret_shown_after_win(self):
        game_id = self.registry.create().id
        _, state = self.registry.guess(game_id, list(SECRET))
        self.assertEqual((state.status, state.secret), ("won", SECRET))

    def test_snapshot_does_not_change(self):
        before = self.registry.create()
        self.registry.guess(before.id, WRONG)
        self.assertEqual((before.guesses_left, before.turns), (8, ()))

    def test_errors(self):
        with self.assertRaises(UnknownGame):
            self.registry.get("nope")
        with self.assertRaises(UnknownGame):
            self.registry.guess("nope", None)
        game_id = self.registry.create().id
        with self.assertRaises(InvalidGuess):
            self.registry.guess(game_id, None)
        self.registry.guess(game_id, list(SECRET))
        with self.assertRaises(GameOver):
            self.registry.guess(game_id, None)

    def test_simultaneous_guesses_stop_at_the_limit(self):
        game_id = self.registry.create().id
        threads_count = 50
        barrier = threading.Barrier(threads_count)
        results = []

        def play():
            barrier.wait()
            try:
                self.registry.guess(game_id, WRONG)
                results.append("ok")
            except GameOver:
                results.append("over")

        threads = [threading.Thread(target=play) for _ in range(threads_count)]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join()

        self.assertEqual(results.count("ok"), 8)
        self.assertEqual(results.count("over"), threads_count - 8)
        self.assertEqual(len(self.registry.get(game_id).turns), 8)


if __name__ == "__main__":
    unittest.main()
