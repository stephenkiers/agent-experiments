import threading
import unittest

from codeduel.duel import Conflict
from codeduel.duel_store import DuelStore, UnknownDuel
from codeduel.players import Player

ANN = Player("a", "Ann")


def in_threads(count, work):
    barrier = threading.Barrier(count)

    def run(n):
        barrier.wait()
        work(n)

    threads = [threading.Thread(target=run, args=(n,)) for n in range(count)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()


class DuelStoreTest(unittest.TestCase):
    def setUp(self):
        self.store = DuelStore()
        with self.store.create(ANN) as duel:
            self.id = duel.id

    def test_unknown(self):
        with self.assertRaises(UnknownDuel), self.store.locked("nope"):
            pass

    def test_lobby_lists_waiting_duels_oldest_first(self):
        with self.store.create(ANN) as duel:
            second = duel.id
        self.assertEqual(self.store.waiting(), [(self.id, ANN), (second, ANN)])
        with self.store.locked(self.id) as duel:
            duel.join(Player("b", "Ben"))
        self.assertEqual(self.store.waiting(), [(second, ANN)])

    def test_one_joiner(self):
        joined = []

        def join(n):
            try:
                with self.store.locked(self.id) as duel:
                    duel.join(Player(str(n), "x"))
                    joined.append(n)
            except Conflict:
                pass

        in_threads(20, join)
        self.assertEqual(len(joined), 1)

    def test_turn_order_holds_under_threads(self):
        ben = Player("b", "Ben")
        with self.store.locked(self.id) as duel:
            duel.join(ben)
            duel.set_secret(ANN, ["red"] * 4)
            duel.set_secret(ben, ["blue"] * 4)
        order = []

        def guess(n):
            player = (ANN, ben)[n % 2]
            for _ in range(20):
                try:
                    with self.store.locked(self.id) as duel:
                        duel.guess(player, ["green"] * 4)
                        order.append(player)
                except Conflict:
                    pass

        in_threads(8, guess)
        self.assertTrue(order)
        self.assertEqual(order, ([ben, ANN] * 8)[:len(order)])
