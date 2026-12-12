import unittest

from codeduel.duel_store import DuelStore
from codeduel.players import Player

HOST = Player("h", "Hana")
JOINER = Player("j", "Jo")


class DuelStoreTest(unittest.TestCase):
    def test_create_and_get(self):
        store = DuelStore()
        first, second = store.create(HOST), store.create(HOST)
        first_id, second_id = first.snapshot().id, second.snapshot().id
        self.assertNotEqual(first_id, second_id)
        self.assertIs(store.get(first_id), first)
        self.assertIs(store.get(second_id), second)

    def test_unknown_id(self):
        self.assertIsNone(DuelStore().get("nope"))

    def test_waiting_is_oldest_first_and_drops_joined_duels(self):
        store = DuelStore()
        duels = [store.create(HOST) for _ in range(3)]
        ids = [duel.snapshot().id for duel in duels]
        self.assertEqual([s.id for s in store.waiting()], ids)
        duels[1].join(JOINER)
        self.assertEqual([s.id for s in store.waiting()], [ids[0], ids[2]])


if __name__ == "__main__":
    unittest.main()
