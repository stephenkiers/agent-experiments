import unittest

from codeduel.duel import Duel, DuelConflict
from codeduel.players import Player
from codeduel.rules import InvalidGuess

HOST = Player("h", "Hana")
JOINER = Player("j", "Jo")
HOST_SECRET = ["red", "red", "blue", "blue"]
JOINER_SECRET = ["green", "green", "yellow", "yellow"]
WRONG = ["orange"] * 4


def waiting():
    return Duel("d1", HOST)


def setup():
    duel = waiting()
    duel.join(JOINER)
    return duel


def started():
    duel = setup()
    duel.set_secret(HOST.id, HOST_SECRET)
    duel.set_secret(JOINER.id, JOINER_SECRET)
    return duel


def play_wrong_rounds(duel, rounds):
    for _ in range(rounds):
        duel.guess(JOINER.id, WRONG)
        duel.guess(HOST.id, WRONG)


def finished():
    duel = started()
    duel.guess(JOINER.id, WRONG)
    duel.guess(HOST.id, JOINER_SECRET)
    return duel


def snapshot(duel):
    ids = (HOST.id, JOINER.id)
    return (
        duel.players, duel.status, duel.turn, duel.winner, duel.draw,
        [duel.secret_of(i) for i in ids], [duel.turns_of(i) for i in ids],
    )


class DuelTest(unittest.TestCase):
    def assertResult(self, duel, status, turn=None, winner=None, draw=False):
        self.assertEqual(
            (duel.status, duel.turn, duel.winner, duel.draw),
            (status, turn, winner, draw),
        )

    def test_status_changes(self):
        duel = waiting()
        self.assertResult(duel, "waiting")
        self.assertEqual(duel.players, [HOST])
        self.assertTrue(duel.has_player(HOST.id))
        self.assertFalse(duel.has_player(JOINER.id))
        duel.join(JOINER)
        self.assertResult(duel, "setup")
        self.assertEqual(duel.players, [HOST, JOINER])
        self.assertTrue(duel.has_player(JOINER.id))
        duel.set_secret(JOINER.id, JOINER_SECRET)
        self.assertResult(duel, "setup")
        self.assertIsNone(duel.secret_of(HOST.id))
        duel.set_secret(HOST.id, [c.upper() for c in HOST_SECRET])
        self.assertResult(duel, "in_progress", turn=JOINER.id)
        self.assertEqual(duel.secret_of(HOST.id), tuple(HOST_SECRET))

    def test_turns_alternate_and_invalid_guess_keeps_turn(self):
        duel = started()
        with self.assertRaises(InvalidGuess):
            duel.guess(JOINER.id, ["red"])
        self.assertResult(duel, "in_progress", turn=JOINER.id)
        self.assertEqual(duel.guesses_left(JOINER.id), 8)
        duel.guess(JOINER.id, WRONG)
        self.assertEqual(duel.turn, HOST.id)
        self.assertEqual(duel.guesses_left(JOINER.id), 7)
        self.assertEqual(duel.guesses_left(HOST.id), 8)
        duel.guess(HOST.id, WRONG)
        self.assertEqual(duel.turn, JOINER.id)

    def test_scored_against_the_other_secret(self):
        duel = started()
        first = duel.guess(JOINER.id, HOST_SECRET[:2] + WRONG[:2])
        second = duel.guess(HOST.id, JOINER_SECRET[:1] + WRONG[:3])
        self.assertEqual(first.feedback, (2, 0))
        self.assertEqual(second.feedback, (1, 0))
        self.assertEqual(duel.turns_of(JOINER.id), [first])
        self.assertEqual(duel.turns_of(HOST.id), [second])

    def test_joiner_wins_after_failed_reply(self):
        duel = started()
        duel.guess(JOINER.id, HOST_SECRET)
        self.assertResult(duel, "in_progress", turn=HOST.id)
        duel.guess(HOST.id, WRONG)
        self.assertResult(duel, "finished", winner=JOINER.id)

    def test_draw_when_host_also_cracks(self):
        duel = started()
        duel.guess(JOINER.id, HOST_SECRET)
        duel.guess(HOST.id, JOINER_SECRET)
        self.assertResult(duel, "finished", draw=True)

    def test_host_wins_at_once(self):
        self.assertResult(finished(), "finished", winner=HOST.id)

    def test_draw_after_eight_each(self):
        duel = started()
        play_wrong_rounds(duel, 7)
        duel.guess(JOINER.id, WRONG)
        self.assertResult(duel, "in_progress", turn=HOST.id)
        duel.guess(HOST.id, WRONG)
        self.assertResult(duel, "finished", draw=True)
        self.assertEqual(duel.guesses_left(HOST.id), 0)
        self.assertEqual(duel.guesses_left(JOINER.id), 0)

    def test_joiner_cracks_on_last_guess_and_host_still_replies(self):
        for reply, winner in ((WRONG, JOINER.id), (JOINER_SECRET, None)):
            with self.subTest(reply=reply):
                duel = started()
                play_wrong_rounds(duel, 7)
                duel.guess(JOINER.id, HOST_SECRET)
                self.assertResult(duel, "in_progress", turn=HOST.id)
                duel.guess(HOST.id, reply)
                self.assertResult(
                    duel, "finished", winner=winner, draw=winner is None
                )

    def test_conflicts_change_nothing(self):
        def half_set():
            duel = setup()
            duel.set_secret(HOST.id, HOST_SECRET)
            return duel

        def join(player):
            return lambda duel: duel.join(player)

        def secret(value):
            return lambda duel: duel.set_secret(HOST.id, value)

        def guess(player_id):
            return lambda duel: duel.guess(player_id, ["bad"])

        other = Player("o", "Ola")
        own = "You can't join your own duel."
        taken = "Someone else already joined this duel."
        locked = "Your secret code is already locked in."
        early = "The duel hasn't started yet."
        cases = (
            (waiting, join(HOST), own),
            (setup, join(HOST), own),
            (setup, join(other), taken),
            (finished, join(other), taken),
            (waiting, secret(["bad"]), "Wait for another player to join."),
            (half_set, secret(["bad"]), locked),
            (started, secret(HOST_SECRET), locked),
            (finished, secret(HOST_SECRET), locked),
            (waiting, guess(HOST.id), early),
            (setup, guess(JOINER.id), early),
            (finished, guess(JOINER.id), "This duel is over."),
            (started, guess(HOST.id), "It's not your turn yet."),
        )
        for make, act, message in cases:
            with self.subTest(state=make.__name__, message=message):
                duel = make()
                before = snapshot(duel)
                with self.assertRaises(DuelConflict) as caught:
                    act(duel)
                self.assertEqual(str(caught.exception), message)
                self.assertEqual(snapshot(duel), before)

    def test_invalid_codes_change_nothing(self):
        for make, act in (
            (setup, lambda duel: duel.set_secret(HOST.id, ["pink"] * 4)),
            (started, lambda duel: duel.guess(JOINER.id, None)),
        ):
            with self.subTest(state=make.__name__):
                duel = make()
                before = snapshot(duel)
                with self.assertRaises(InvalidGuess):
                    act(duel)
                self.assertEqual(snapshot(duel), before)


if __name__ == "__main__":
    unittest.main()
