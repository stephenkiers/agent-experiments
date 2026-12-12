import unittest

from codeduel.duel import (
    FINISHED,
    IN_PROGRESS,
    SETUP,
    WAITING,
    Duel,
    NotAllowed,
    NotInDuel,
)
from codeduel.game import Feedback, InvalidGuess, Turn

HOST_SECRET = ["red", "red", "red", "red"]
JOINER_SECRET = ["blue", "blue", "blue", "blue"]
MISS = ["purple"] * 4
BAD = ["pink"] * 4


def waiting():
    return Duel("host")


def setup():
    duel = waiting()
    duel.join("joiner")
    return duel


def started():
    duel = setup()
    duel.set_secret("host", HOST_SECRET)
    duel.set_secret("joiner", JOINER_SECRET)
    return duel


def play_round(duel, joiner_cracks=False, host_cracks=False):
    # Each player cracks by guessing the other's secret.
    duel.guess("joiner", HOST_SECRET if joiner_cracks else MISS)
    duel.guess("host", JOINER_SECRET if host_cracks else MISS)


def state(duel):
    return (
        duel.player_ids,
        duel.status,
        duel.turn,
        duel.winner,
        duel.draw,
        [(duel.secret(p), duel.turns(p)) for p in duel.player_ids],
    )


class SetupTests(unittest.TestCase):
    def assert_unchanged(self, duel, error, call, *args):
        before = state(duel)
        with self.assertRaises(error):
            call(*args)
        self.assertEqual(state(duel), before)

    def test_each_status(self):
        duel = waiting()
        self.assertEqual(
            (duel.status, duel.turn, duel.player_ids), (WAITING, None, ("host",))
        )
        duel.join("joiner")
        self.assertEqual(
            (duel.status, duel.turn, duel.player_ids),
            (SETUP, None, ("host", "joiner")),
        )
        duel.set_secret("joiner", JOINER_SECRET)
        self.assertEqual((duel.status, duel.turn), (SETUP, None))
        self.assertTrue(duel.has_secret("joiner"))
        self.assertFalse(duel.has_secret("host"))
        self.assertIsNone(duel.secret("host"))
        duel.set_secret("host", ["RED"] * 4)
        self.assertEqual(duel.secret("host"), tuple(HOST_SECRET))
        self.assertEqual((duel.status, duel.turn), (IN_PROGRESS, "joiner"))
        self.assertEqual((duel.winner, duel.draw), (None, False))
        duel.guess("joiner", MISS)
        self.assertEqual(duel.turn, "host")
        duel.guess("host", JOINER_SECRET)
        self.assertEqual((duel.status, duel.turn), (FINISHED, None))

    def test_bad_joins(self):
        duel = waiting()
        self.assert_unchanged(duel, NotAllowed, duel.join, "host")
        duel.join("joiner")
        for player in ("host", "joiner", "third"):
            self.assert_unchanged(duel, NotAllowed, duel.join, player)

    def test_secret_while_waiting(self):
        duel = waiting()
        self.assert_unchanged(duel, NotAllowed, duel.set_secret, "host", HOST_SECRET)

    def test_secret_is_locked(self):
        duel = setup()
        duel.set_secret("host", HOST_SECRET)
        self.assert_unchanged(duel, NotAllowed, duel.set_secret, "host", MISS)
        duel.set_secret("joiner", JOINER_SECRET)
        self.assert_unchanged(duel, NotAllowed, duel.set_secret, "host", MISS)

    def test_outsider(self):
        for duel in (waiting(), setup(), started()):
            for value in (MISS, BAD):
                self.assert_unchanged(duel, NotInDuel, duel.set_secret, "x", value)
                self.assert_unchanged(duel, NotInDuel, duel.guess, "x", value)
            with self.assertRaises(NotInDuel):
                duel.check_player("x")

    def test_invalid_values(self):
        duel = setup()
        self.assert_unchanged(duel, InvalidGuess, duel.set_secret, "host", BAD)
        duel = started()
        self.assert_unchanged(duel, InvalidGuess, duel.guess, "joiner", BAD)

    def test_guess_not_allowed(self):
        duel = waiting()
        self.assert_unchanged(duel, NotAllowed, duel.guess, "host", MISS)
        duel = setup()
        duel.set_secret("joiner", JOINER_SECRET)
        self.assert_unchanged(duel, NotAllowed, duel.guess, "joiner", MISS)
        duel = started()
        self.assert_unchanged(duel, NotAllowed, duel.guess, "host", MISS)
        self.assert_unchanged(duel, NotAllowed, duel.guess, "host", BAD)
        play_round(duel, joiner_cracks=True)
        for player in duel.player_ids:
            self.assert_unchanged(duel, NotAllowed, duel.guess, player, MISS)


class PlayTests(unittest.TestCase):
    def assert_finished(self, duel, winner):
        self.assertEqual(
            (duel.status, duel.turn, duel.winner, duel.draw),
            (FINISHED, None, winner, winner is None),
        )

    def test_scores_against_opponents_secret(self):
        duel = started()
        guess = ["blue", "red", "red", "red"]
        self.assertEqual(duel.guess("joiner", guess), Feedback(3, 0))
        self.assertEqual(duel.guess("host", guess), Feedback(1, 0))
        self.assertEqual(duel.turns("joiner"), (Turn(tuple(guess), Feedback(3, 0)),))
        self.assertEqual(duel.guesses_left("joiner"), 7)

    def test_joiner_cracks_host_misses(self):
        duel = started()
        duel.guess("joiner", HOST_SECRET)
        self.assertEqual(
            (duel.status, duel.turn, duel.winner, duel.draw),
            (IN_PROGRESS, "host", None, False),
        )
        duel.guess("host", MISS)
        self.assert_finished(duel, "joiner")

    def test_both_crack(self):
        duel = started()
        play_round(duel, joiner_cracks=True, host_cracks=True)
        self.assert_finished(duel, None)

    def test_only_host_cracks(self):
        duel = started()
        play_round(duel, host_cracks=True)
        self.assert_finished(duel, "host")

    def test_nobody_cracks(self):
        duel = started()
        for _ in range(7):
            play_round(duel)
        self.assertEqual(duel.status, IN_PROGRESS)
        play_round(duel)
        self.assert_finished(duel, None)
        self.assertEqual(duel.guesses_left("host"), 0)
        self.assertEqual(duel.guesses_left("joiner"), 0)

    def test_joiner_cracks_on_last_guess(self):
        for host_cracks, winner in ((False, "joiner"), (True, None)):
            duel = started()
            for _ in range(7):
                play_round(duel)
            duel.guess("joiner", HOST_SECRET)
            self.assertEqual((duel.status, duel.turn), (IN_PROGRESS, "host"))
            duel.guess("host", JOINER_SECRET if host_cracks else MISS)
            self.assert_finished(duel, winner)


if __name__ == "__main__":
    unittest.main()
