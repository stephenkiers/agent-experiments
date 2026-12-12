import threading
import unittest

from codeduel.duel import NotAllowed, NotInDuel
from codeduel.duel_registry import DuelRegistry, UnknownDuel
from codeduel.players import Player

HOST = Player("h", "Hana")
JOINER = Player("j", "Jo")
OUTSIDER = Player("o", "Oz")

HOST_SECRET = ["red", "red", "red", "red"]
JOINER_SECRET = ["blue", "blue", "blue", "blue"]
MISS = ["green", "green", "green", "green"]


def race(calls):
    """Start every call at once; return how many succeeded and were refused."""
    barrier = threading.Barrier(len(calls))
    results = []

    def run(call):
        barrier.wait()
        try:
            call()
            results.append(True)
        except NotAllowed:
            results.append(False)

    threads = [threading.Thread(target=run, args=(c,)) for c in calls]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()
    return results.count(True), results.count(False)


class DuelRegistryTest(unittest.TestCase):
    def setUp(self):
        self.duels = DuelRegistry()
        self.id = self.duels.create(HOST).id

    def start(self):
        self.duels.join(self.id, JOINER)
        self.duels.set_secret(self.id, HOST, HOST_SECRET)
        return self.duels.set_secret(self.id, JOINER, JOINER_SECRET)

    def test_full_duel_shows_secrets_only_at_the_end(self):
        earlier = [
            self.duels.get(self.id, HOST),
            self.duels.join(self.id, JOINER),
            self.duels.set_secret(self.id, HOST, HOST_SECRET),
            self.duels.set_secret(self.id, JOINER, JOINER_SECRET),
        ]
        # The joiner cracks it; the host still gets their guess.
        feedback, state = self.duels.guess(self.id, JOINER, HOST_SECRET)
        self.assertEqual(feedback.exact, 4)
        earlier.append(state)
        for state in earlier:
            self.assertIsNone(state.secrets)

        _, end = self.duels.guess(self.id, HOST, MISS)
        self.assertEqual(end.status, "finished")
        self.assertEqual(end.winner, JOINER.id)
        self.assertFalse(end.draw)
        self.assertIsNone(end.turn)
        self.assertEqual(
            end.secrets,
            {HOST.id: tuple(HOST_SECRET), JOINER.id: tuple(JOINER_SECRET)},
        )
        self.assertEqual([p.player for p in end.players], [HOST, JOINER])
        self.assertEqual([p.guesses_left for p in end.players], [7, 7])
        self.assertEqual(self.duels.get(self.id, JOINER), end)

    def test_lobby_lists_waiting_duels_oldest_first(self):
        second = self.duels.create(HOST).id
        third = self.duels.create(JOINER).id
        self.assertEqual(
            self.duels.lobby(),
            [(self.id, HOST), (second, HOST), (third, JOINER)],
        )
        self.duels.join(self.id, JOINER)
        self.assertEqual(self.duels.lobby(), [(second, HOST), (third, JOINER)])

    def test_unknown_duel(self):
        calls = (
            lambda: self.duels.join("nope", JOINER),
            lambda: self.duels.get("nope", HOST),
            lambda: self.duels.set_secret("nope", HOST, None),
            lambda: self.duels.guess("nope", HOST, None),
        )
        for call in calls:
            with self.assertRaises(UnknownDuel):
                call()

    def test_outsider_cannot_read(self):
        with self.assertRaises(NotInDuel):
            self.duels.get(self.id, OUTSIDER)
        self.start()
        with self.assertRaises(NotInDuel):
            self.duels.get(self.id, OUTSIDER)

    def test_old_snapshot_does_not_change(self):
        old = self.start()
        self.duels.guess(self.id, JOINER, MISS)
        self.assertEqual(old.turn, JOINER.id)
        self.assertEqual(old.players[1].turns, ())
        self.assertEqual(old.players[1].guesses_left, 8)

    def test_only_one_of_many_joins_succeeds(self):
        calls = [
            lambda p=Player(str(n), "Kid"): self.duels.join(self.id, p)
            for n in range(50)
        ]
        self.assertEqual(race(calls), (1, 49))
        self.assertEqual(self.duels.lobby(), [])

    def test_only_one_of_many_guesses_succeeds(self):
        self.start()
        calls = [lambda: self.duels.guess(self.id, JOINER, MISS)] * 50
        self.assertEqual(race(calls), (1, 49))
        self.assertEqual(len(self.duels.get(self.id, JOINER).players[1].turns), 1)


if __name__ == "__main__":
    unittest.main()
