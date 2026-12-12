import unittest

from codeduel.duel_store import DuelNotFound, DuelStore
from codeduel.players import Player

ANN = Player("a", "Ann")
BEN = Player("b", "Ben")


class DuelStoreTest(unittest.TestCase):
    def setUp(self):
        self.store = DuelStore()

    def test_create_and_open(self):
        duel_id = self.store.create(ANN)
        with self.store.open(duel_id) as duel:
            self.assertEqual((duel.id, duel.host), (duel_id, ANN))

    def test_unknown_duel(self):
        with self.assertRaises(DuelNotFound):
            with self.store.open("nope"):
                pass

    def test_lock_is_held_in_the_block_and_released_on_errors(self):
        duel_id = self.store.create(ANN)
        with self.assertRaises(RuntimeError):
            with self.store.open(duel_id):
                self.assertTrue(self.store._lock.locked())
                raise RuntimeError
        self.assertFalse(self.store._lock.locked())

    def test_waiting_is_oldest_first_and_skips_joined_duels(self):
        first, second, third = (self.store.create(ANN) for _ in range(3))
        with self.store.open(second) as duel:
            duel.join(BEN)
        self.assertEqual(self.store.waiting(), [(first, ANN), (third, ANN)])


if __name__ == "__main__":
    unittest.main()
