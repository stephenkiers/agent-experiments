import dataclasses
import threading
import unittest

from codeduel.duel import FINISHED, IN_PROGRESS, SETUP, WAITING, Duel, DuelConflict
from codeduel.players import Player
from codeduel.rules import Feedback

HOST = Player("h", "Hana")
JOINER = Player("j", "Jo")
OTHER = Player("o", "Oli")

HOST_SECRET = ("red", "red", "blue", "blue")
JOINER_SECRET = ("green", "green", "yellow", "yellow")
MISS = ("orange", "orange", "purple", "purple")


def started(max_guesses=8):
    duel = Duel("d", HOST, max_guesses)
    duel.join(JOINER)
    duel.set_secret(HOST.id, HOST_SECRET)
    duel.set_secret(JOINER.id, JOINER_SECRET)
    return duel


def play_round(duel, joiner_cracks=False, host_cracks=False):
    duel.guess(JOINER.id, HOST_SECRET if joiner_cracks else MISS)
    return duel.guess(HOST.id, JOINER_SECRET if host_cracks else MISS)


class DuelTest(unittest.TestCase):
    def assert_state(self, snapshot, status, turn=None, winner=None, draw=False,
                     secrets_set=(True, True)):
        self.assertEqual(
            (snapshot.status, snapshot.turn, snapshot.winner, snapshot.draw),
            (status, turn, winner, draw),
        )
        self.assertEqual(tuple(p.secret_set for p in snapshot.players), secrets_set)
        if status != FINISHED:
            self.assertTrue(all(p.secret is None for p in snapshot.players))

    def assert_refused(self, duel, action, *args):
        before = duel.snapshot()
        with self.assertRaises(DuelConflict):
            action(*args)
        self.assertEqual(duel.snapshot(), before)

    def assert_revealed(self, snapshot):
        self.assertEqual(snapshot.player(HOST.id).secret, HOST_SECRET)
        self.assertEqual(snapshot.player(JOINER.id).secret, JOINER_SECRET)

    def test_each_status_in_order(self):
        duel = Duel("d", HOST)
        self.assert_state(duel.snapshot(), WAITING, secrets_set=(False,))
        self.assertTrue(duel.has_player(HOST.id))
        self.assertFalse(duel.has_player(JOINER.id))
        self.assert_state(duel.join(JOINER), SETUP, secrets_set=(False, False))
        self.assertTrue(duel.has_player(JOINER.id))
        self.assert_state(duel.set_secret(HOST.id, HOST_SECRET), SETUP,
                          secrets_set=(True, False))
        self.assert_state(duel.set_secret(JOINER.id, JOINER_SECRET), IN_PROGRESS,
                          turn=JOINER.id)
        self.assert_state(duel.guess(JOINER.id, MISS), IN_PROGRESS, turn=HOST.id)
        self.assert_state(duel.guess(HOST.id, MISS), IN_PROGRESS, turn=JOINER.id)
        snapshot = play_round(duel, host_cracks=True)
        self.assert_state(snapshot, FINISHED, winner=HOST.id)
        self.assert_revealed(snapshot)
        self.assertEqual([p.id for p in snapshot.players], [HOST.id, JOINER.id])

    def test_refused_joins(self):
        duel = Duel("d", HOST)
        self.assert_refused(duel, duel.join, HOST)
        duel.join(JOINER)
        for player in (HOST, JOINER, OTHER):
            self.assert_refused(duel, duel.join, player)

    def test_refused_secrets(self):
        duel = Duel("d", HOST)
        self.assert_refused(duel, duel.set_secret, HOST.id, HOST_SECRET)
        duel.join(JOINER)
        duel.set_secret(HOST.id, HOST_SECRET)
        self.assert_refused(duel, duel.set_secret, HOST.id, MISS)
        duel.set_secret(JOINER.id, JOINER_SECRET)
        self.assert_refused(duel, duel.set_secret, JOINER.id, MISS)
        self.assert_revealed(play_round(duel, True, True))
        self.assert_refused(duel, duel.set_secret, HOST.id, MISS)

    def test_refused_guesses(self):
        duel = Duel("d", HOST)
        self.assert_refused(duel, duel.guess, HOST.id, MISS)
        duel.join(JOINER)
        self.assert_refused(duel, duel.guess, JOINER.id, MISS)
        duel.set_secret(HOST.id, HOST_SECRET)
        duel.set_secret(JOINER.id, JOINER_SECRET)
        self.assert_refused(duel, duel.guess, HOST.id, MISS)
        duel.guess(JOINER.id, MISS)
        self.assert_refused(duel, duel.guess, JOINER.id, MISS)
        duel.guess(HOST.id, JOINER_SECRET)
        self.assert_refused(duel, duel.guess, JOINER.id, MISS)

    def test_scored_against_the_opponents_secret(self):
        duel = started()
        snapshot = duel.guess(JOINER.id, HOST_SECRET)
        self.assertEqual(snapshot.player(JOINER.id).turns[0].feedback, Feedback(4, 0))
        snapshot = duel.guess(HOST.id, HOST_SECRET)
        self.assertEqual(snapshot.player(HOST.id).turns[0].feedback, Feedback(0, 0))

    def test_joiner_cracks_host_misses(self):
        duel = started()
        snapshot = duel.guess(JOINER.id, HOST_SECRET)
        self.assert_state(snapshot, IN_PROGRESS, turn=HOST.id)
        snapshot = duel.guess(HOST.id, MISS)
        self.assert_state(snapshot, FINISHED, winner=JOINER.id)
        self.assert_revealed(snapshot)

    def test_both_crack_is_a_draw(self):
        self.assert_state(play_round(started(), True, True), FINISHED, draw=True)

    def test_joiner_misses_host_cracks(self):
        self.assert_state(play_round(started(), host_cracks=True), FINISHED, winner=HOST.id)

    def test_host_gets_the_last_guess(self):
        duel = started()
        for _ in range(7):
            play_round(duel)
        self.assert_state(duel.guess(JOINER.id, HOST_SECRET), IN_PROGRESS, turn=HOST.id)
        snapshot = duel.guess(HOST.id, MISS)
        self.assert_state(snapshot, FINISHED, winner=JOINER.id)
        self.assertEqual(snapshot.guesses_left(HOST.id), 0)

    def test_eight_misses_each_is_a_draw(self):
        duel = started()
        for _ in range(8):
            snapshot = play_round(duel)
        self.assert_state(snapshot, FINISHED, draw=True)
        self.assert_revealed(snapshot)
        self.assertEqual(snapshot.guesses_left(HOST.id), 0)
        self.assertEqual(snapshot.guesses_left(JOINER.id), 0)

    def test_snapshot_does_not_change(self):
        duel = started()
        before = duel.snapshot()
        duel.guess(JOINER.id, MISS)
        self.assertEqual(before.turn, JOINER.id)
        self.assertEqual(before.player(JOINER.id).turns, ())
        with self.assertRaises(dataclasses.FrozenInstanceError):
            before.status = FINISHED


class DuelThreadTest(unittest.TestCase):
    def successes(self, actions):
        barrier = threading.Barrier(len(actions))
        results = []

        def run(action):
            barrier.wait()
            try:
                results.append(action())
            except DuelConflict:
                pass

        threads = [threading.Thread(target=run, args=(action,)) for action in actions]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join()
        return len(results)

    def test_only_one_join_succeeds(self):
        duel = Duel("d", HOST)
        players = [Player(str(n), "p") for n in range(32)]
        self.assertEqual(self.successes([lambda p=p: duel.join(p) for p in players]), 1)
        self.assertEqual(len(duel.snapshot().players), 2)

    def test_only_one_guess_per_turn_succeeds(self):
        duel = started()
        self.assertEqual(self.successes([lambda: duel.guess(JOINER.id, MISS)] * 32), 1)
        self.assertEqual(len(duel.snapshot().player(JOINER.id).turns), 1)


if __name__ == "__main__":
    unittest.main()
