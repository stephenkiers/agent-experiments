import unittest

from codeduel.duel import (FINISHED, IN_PROGRESS, SETUP, WAITING, Duel,
                           NotAllowed)
from codeduel.players import Player
from codeduel.rules import Feedback

HOST, JOINER = Player("h", "Hana"), Player("j", "Jo")
HOST_SECRET = ("red", "red", "blue", "blue")
JOINER_SECRET = ("green", "green", "yellow", "yellow")
MISS = ("orange", "orange", "orange", "orange")


def waiting():
    return Duel("d1", HOST)


def setup():
    duel = waiting()
    duel.join(JOINER)
    return duel


def started():
    duel = setup()
    duel.set_secret("h", HOST_SECRET)
    duel.set_secret("j", JOINER_SECRET)
    return duel


def play_round(duel, joiner_cracks=False, host_cracks=False):
    duel.add_guess("j", HOST_SECRET if joiner_cracks else MISS)
    duel.add_guess("h", JOINER_SECRET if host_cracks else MISS)


def snapshot(duel):
    return [(s.player, s.secret, list(s.history)) for s in duel.seats]


class DuelTest(unittest.TestCase):
    def assert_state(self, duel, status, turn=None, winner=None, draw=False):
        self.assertEqual(
            (duel.status, duel.turn, duel.winner, duel.draw),
            (status, turn, winner, draw))

    def assert_refused(self, duel, can, action, *args):
        before = snapshot(duel)
        self.assertFalse(can(args[0] if isinstance(args[0], str)
                             else args[0].id))
        with self.assertRaises(NotAllowed):
            action(*args)
        self.assertEqual(snapshot(duel), before)

    def test_waiting(self):
        duel = waiting()
        self.assert_state(duel, WAITING)
        self.assertEqual((duel.id, duel.max_guesses), ("d1", 8))
        self.assertIs(duel.seat("h").player, HOST)
        self.assertIsNone(duel.seat("j"))
        self.assertTrue(duel.can_join("j"))
        self.assert_refused(duel, duel.can_join, duel.join, HOST)
        self.assert_refused(duel, duel.can_set_secret, duel.set_secret,
                            "h", HOST_SECRET)
        self.assert_refused(duel, duel.can_guess, duel.add_guess, "h", MISS)

    def test_setup_in_either_order(self):
        for first, second in (("h", "j"), ("j", "h")):
            duel = setup()
            self.assert_state(duel, SETUP)
            self.assert_refused(duel, duel.can_join, duel.join,
                                Player("x", "Xi"))
            self.assert_refused(duel, duel.can_set_secret, duel.set_secret,
                                "x", MISS)
            self.assert_refused(duel, duel.can_guess, duel.add_guess,
                                "j", MISS)
            duel.set_secret(first, HOST_SECRET)
            self.assert_state(duel, SETUP)
            self.assert_refused(duel, duel.can_set_secret, duel.set_secret,
                                first, MISS)
            duel.set_secret(second, JOINER_SECRET)
            self.assert_state(duel, IN_PROGRESS, turn="j")

    def test_in_progress_refusals(self):
        duel = started()
        self.assert_refused(duel, duel.can_join, duel.join, Player("x", "Xi"))
        self.assert_refused(duel, duel.can_set_secret, duel.set_secret,
                            "h", MISS)
        self.assert_refused(duel, duel.can_guess, duel.add_guess, "h", MISS)
        self.assert_refused(duel, duel.can_guess, duel.add_guess, "x", MISS)

    def test_turns_alternate(self):
        duel = started()
        for turn in ("j", "h", "j", "h"):
            self.assert_state(duel, IN_PROGRESS, turn=turn)
            duel.add_guess(turn, MISS)
        self.assertEqual(duel.guesses_left("h"), 6)
        self.assertEqual(duel.guesses_left("j"), 6)

    def test_scored_against_the_opponent(self):
        duel = started()
        self.assertEqual(duel.add_guess("j", HOST_SECRET), Feedback(4, 0))
        self.assertEqual(duel.add_guess("h", HOST_SECRET), Feedback(0, 0))
        self.assertEqual(duel.seat("j").history,
                         [(HOST_SECRET, Feedback(4, 0))])

    def test_joiner_wins_only_after_the_host_misses(self):
        duel = started()
        duel.add_guess("j", HOST_SECRET)
        self.assert_state(duel, IN_PROGRESS, turn="h")
        duel.add_guess("h", MISS)
        self.assert_state(duel, FINISHED, winner="j")

    def test_both_crack_is_a_draw(self):
        duel = started()
        play_round(duel, joiner_cracks=True, host_cracks=True)
        self.assert_state(duel, FINISHED, draw=True)

    def test_host_wins_at_once(self):
        duel = started()
        play_round(duel, host_cracks=True)
        self.assert_state(duel, FINISHED, winner="h")
        for player_id in ("h", "j"):
            self.assert_refused(duel, duel.can_guess, duel.add_guess,
                                player_id, MISS)
            self.assert_refused(duel, duel.can_set_secret, duel.set_secret,
                                player_id, MISS)
        self.assert_refused(duel, duel.can_join, duel.join, Player("x", "Xi"))

    def test_eighth_round(self):
        cases = (
            (False, False, None, True),
            (True, False, "j", False),
            (False, True, "h", False),
            (True, True, None, True),
        )
        for joiner_cracks, host_cracks, winner, draw in cases:
            with self.subTest(joiner=joiner_cracks, host=host_cracks):
                duel = started()
                for _ in range(7):
                    play_round(duel)
                duel.add_guess("j", HOST_SECRET if joiner_cracks else MISS)
                self.assert_state(duel, IN_PROGRESS, turn="h")
                duel.add_guess("h", JOINER_SECRET if host_cracks else MISS)
                self.assert_state(duel, FINISHED, winner=winner, draw=draw)
                self.assertEqual(duel.guesses_left("h"), 0)
                self.assertEqual(duel.guesses_left("j"), 0)


if __name__ == "__main__":
    unittest.main()
