import unittest

from codeduel.duel import Conflict, Duel, NotInDuel
from codeduel.players import new_player
from codeduel.rules import InvalidGuess

HOST_SECRET = ["red", "red", "blue", "blue"]
GUEST_SECRET = ["green", "green", "yellow", "yellow"]
MISS = ["orange"] * 4


class DuelTest(unittest.TestCase):
    def setUp(self):
        self.host, self.guest, self.other = map(new_player, ("H", "G", "O"))
        self.duel = Duel("d", self.host, 8)

    def start(self):
        self.duel.join(self.guest)
        self.duel.set_secret(self.host.id, HOST_SECRET)
        self.duel.set_secret(self.guest.id, GUEST_SECRET)

    def round(self, guest_cracks=False, host_cracks=False):
        self.duel.make_guess(self.guest.id, HOST_SECRET if guest_cracks else MISS)
        self.duel.make_guess(self.host.id, GUEST_SECRET if host_cracks else MISS)

    def assert_result(self, winner):
        self.assertEqual(
            (self.duel.status, self.duel.turn, self.duel.winner, self.duel.draw),
            ("finished", None, winner and winner.id, winner is None))

    def snapshot(self):
        return (self.duel.status, self.duel.turn, self.duel.guest, dict(self.duel.secrets),
                {key: list(value) for key, value in self.duel.history.items()})

    def assert_rejected(self, error, action, *args):
        before = self.snapshot()
        with self.assertRaises(error):
            action(*args)
        self.assertEqual(self.snapshot(), before)

    def test_states_and_turns(self):
        self.assertEqual((self.duel.status, self.duel.turn), ("waiting", None))
        self.duel.join(self.guest)
        self.assertEqual((self.duel.status, self.duel.turn), ("setup", None))
        self.duel.set_secret(self.host.id, HOST_SECRET)
        self.assertEqual(self.duel.status, "setup")
        self.duel.set_secret(self.guest.id, GUEST_SECRET)
        self.assertEqual((self.duel.status, self.duel.turn), ("in_progress", self.guest.id))
        self.duel.make_guess(self.guest.id, MISS)
        self.assertEqual(self.duel.turn, self.host.id)
        self.assertEqual((self.duel.winner, self.duel.draw), (None, False))

    def test_guess_is_scored_against_the_other_secret(self):
        self.start()
        self.assertEqual(self.duel.make_guess(self.guest.id, HOST_SECRET), (4, 0))
        self.assertEqual(self.duel.make_guess(self.host.id, HOST_SECRET), (0, 0))

    def test_guest_wins_only_after_the_reply(self):
        self.start()
        self.duel.make_guess(self.guest.id, HOST_SECRET)
        self.assertEqual((self.duel.status, self.duel.turn, self.duel.winner),
                         ("in_progress", self.host.id, None))
        self.duel.make_guess(self.host.id, MISS)
        self.assert_result(self.guest)

    def test_both_crack(self):
        self.start()
        self.round(guest_cracks=True, host_cracks=True)
        self.assert_result(None)

    def test_host_wins_at_once(self):
        self.start()
        self.round(host_cracks=True)
        self.assert_result(self.host)

    def test_both_miss_all_eight(self):
        self.start()
        for _ in range(7):
            self.round()
        self.assertEqual(self.duel.status, "in_progress")
        self.round()
        self.assert_result(None)
        self.assert_rejected(Conflict, self.duel.make_guess, self.guest.id, MISS)

    def test_guest_cracks_on_last_guess(self):
        self.start()
        for _ in range(7):
            self.round()
        self.duel.make_guess(self.guest.id, HOST_SECRET)
        self.assertEqual(self.duel.turn, self.host.id)
        self.duel.make_guess(self.host.id, MISS)
        self.assert_result(self.guest)

    def test_host_cracks_on_last_guess(self):
        self.start()
        for _ in range(7):
            self.round()
        self.round(host_cracks=True)
        self.assert_result(self.host)

    def test_rejected_actions(self):
        duel = self.duel
        self.assert_rejected(Conflict, duel.set_secret, self.host.id, HOST_SECRET)
        self.assert_rejected(Conflict, duel.join, self.host)
        self.assert_rejected(NotInDuel, duel.set_secret, self.other.id, HOST_SECRET)
        duel.join(self.guest)
        self.assert_rejected(Conflict, duel.join, self.other)
        self.assert_rejected(Conflict, duel.make_guess, self.guest.id, MISS)
        self.assert_rejected(InvalidGuess, duel.set_secret, self.host.id, ["pink"] * 4)
        duel.set_secret(self.host.id, HOST_SECRET)
        self.assert_rejected(Conflict, duel.set_secret, self.host.id, MISS)
        self.assert_rejected(Conflict, duel.make_guess, self.guest.id, MISS)
        duel.set_secret(self.guest.id, GUEST_SECRET)
        self.assert_rejected(Conflict, duel.set_secret, self.host.id, MISS)
        self.assert_rejected(Conflict, duel.make_guess, self.host.id, MISS)
        self.assert_rejected(InvalidGuess, duel.make_guess, self.guest.id, ["red"])
        self.assert_rejected(NotInDuel, duel.make_guess, self.other.id, MISS)
