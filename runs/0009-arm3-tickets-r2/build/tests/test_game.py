import threading
import unittest

from codeduel.game import IN_PROGRESS, LOST, WON, Game, GameFinished, Turn

SECRET = ("red", "blue", "green", "yellow")
WRONG = ("red", "red", "purple", "purple")


def new_game():
    return Game("game-1", SECRET)


class GameTest(unittest.TestCase):
    def test_new_game(self):
        snapshot = new_game().snapshot()
        self.assertEqual(snapshot.id, "game-1")
        self.assertEqual(snapshot.status, IN_PROGRESS)
        self.assertEqual(snapshot.max_guesses, 8)
        self.assertEqual(snapshot.guesses_left, 8)
        self.assertEqual(snapshot.turns, ())
        self.assertIsNone(snapshot.secret)

    def test_wrong_guess(self):
        game = new_game()
        snapshot = game.guess(WRONG)
        self.assertEqual(snapshot.turns, (Turn(WRONG, (1, 0)),))
        self.assertEqual(snapshot.status, IN_PROGRESS)
        self.assertEqual(snapshot.guesses_left, 7)
        self.assertIsNone(snapshot.secret)
        self.assertEqual(game.snapshot(), snapshot)

    def test_win_on_first_and_last_turn(self):
        for wrong_turns in (0, 7):
            with self.subTest(wrong_turns=wrong_turns):
                game = new_game()
                for _ in range(wrong_turns):
                    game.guess(WRONG)
                snapshot = game.guess(SECRET)
                self.assertEqual(snapshot.status, WON)
                self.assertEqual(snapshot.guesses_left, 7 - wrong_turns)
                self.assertEqual(snapshot.secret, SECRET)
                self.assertEqual(game.snapshot(), snapshot)

    def test_loss(self):
        game = new_game()
        for _ in range(8):
            snapshot = game.guess(WRONG)
        self.assertEqual(snapshot.status, LOST)
        self.assertEqual(snapshot.guesses_left, 0)
        self.assertEqual(snapshot.secret, SECRET)
        self.assertEqual(game.snapshot(), snapshot)

    def test_guess_on_finished_game(self):
        for name, guesses in (("won", [SECRET]), ("lost", [WRONG] * 8)):
            with self.subTest(name):
                game = new_game()
                for guess in guesses:
                    game.guess(guess)
                before = game.snapshot()
                with self.assertRaises(GameFinished):
                    game.guess(SECRET)
                self.assertEqual(game.snapshot(), before)

    def test_snapshot_does_not_change(self):
        game = new_game()
        earlier = game.guess(WRONG)
        game.guess(SECRET)
        self.assertEqual(len(earlier.turns), 1)
        self.assertEqual(earlier.status, IN_PROGRESS)
        self.assertIsNone(earlier.secret)

    def test_concurrent_guesses_cannot_exceed_limit(self):
        game = new_game()
        threads_count = 50
        barrier = threading.Barrier(threads_count)
        results = []

        def play():
            barrier.wait()
            try:
                results.append(game.guess(WRONG))
            except GameFinished:
                results.append(None)

        threads = [threading.Thread(target=play) for _ in range(threads_count)]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join()

        played = [snapshot for snapshot in results if snapshot is not None]
        self.assertEqual(len(results), threads_count)
        self.assertEqual(sorted(s.guesses_left for s in played), list(range(8)))
        self.assertEqual(len(game.snapshot().turns), 8)


if __name__ == "__main__":
    unittest.main()
