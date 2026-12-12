import threading
import unittest

from codeduel.duel import Duel, DuelConflict, NotAPlayer
from codeduel.player import InvalidName, Player, parse_name
from codeduel.rules import InvalidGuess

HOST = Player("h", "Hana")
JOINER = Player("j", "Jo")
HOST_CODE = ["red", "red", "blue", "blue"]
JOINER_CODE = ["green", "green", "yellow", "yellow"]
MISS = ["purple"] * 4


def started():
    duel = Duel("d", HOST)
    duel.join(JOINER)
    duel.set_secret("h", HOST_CODE)
    duel.set_secret("j", JOINER_CODE)
    return duel


def play_round(duel, joiner_cracks=False, host_cracks=False):
    duel.make_guess("j", HOST_CODE if joiner_cracks else MISS)
    return duel.make_guess("h", JOINER_CODE if host_cracks else MISS)


class NameTests(unittest.TestCase):
    def test_names(self):
        self.assertEqual(parse_name("  Jo \n"), "Jo")
        self.assertEqual(parse_name("a"), "a")
        self.assertEqual(parse_name(" " + "a" * 20 + " "), "a" * 20)
        for bad in ("", "   ", "a" * 21, None, 5, ["Jo"]):
            with self.subTest(bad=bad), self.assertRaises(InvalidName):
                parse_name(bad)


class DuelTests(unittest.TestCase):
    def assertResult(self, state, winner, draw):
        self.assertEqual(
            (state.status, state.turn, state.winner, state.draw),
            ("finished", None, winner, draw))

    def test_statuses_and_refusals(self):
        duel = Duel("d", HOST)
        self.assertEqual(duel.state().status, "waiting")
        for action in (lambda: duel.join(HOST),
                       lambda: duel.set_secret("h", HOST_CODE),
                       lambda: duel.make_guess("h", MISS)):
            self.assertRaises(DuelConflict, action)
        self.assertEqual(duel.join(JOINER).status, "setup")
        self.assertRaises(DuelConflict, duel.join, Player("x", "X"))
        self.assertRaises(DuelConflict, duel.make_guess, "j", MISS)
        self.assertEqual(duel.set_secret("h", HOST_CODE).status, "setup")
        self.assertRaises(DuelConflict, duel.set_secret, "h", JOINER_CODE)
        state = duel.set_secret("j", JOINER_CODE)
        self.assertEqual((state.status, state.turn), ("in_progress", "j"))
        self.assertRaises(DuelConflict, duel.set_secret, "j", HOST_CODE)
        self.assertRaises(DuelConflict, duel.make_guess, "h", MISS)

    def test_outsiders(self):
        duel = started()
        self.assertRaises(NotAPlayer, duel.check_player, "x")
        self.assertRaises(NotAPlayer, duel.make_guess, "x", MISS)
        self.assertRaises(NotAPlayer, duel.set_secret, "x", MISS)

    def test_joiner_cracks_and_host_misses(self):
        duel = started()
        state = duel.make_guess("j", HOST_CODE)
        self.assertEqual((state.status, state.turn), ("in_progress", "h"))
        self.assertResult(duel.make_guess("h", MISS), "j", False)
        self.assertRaises(DuelConflict, duel.make_guess, "j", MISS)

    def test_both_crack(self):
        self.assertResult(play_round(started(), True, True), None, True)

    def test_only_host_cracks(self):
        self.assertResult(play_round(started(), host_cracks=True), "h", False)

    def test_both_crack_on_the_last_guess(self):
        duel = started()
        for _ in range(7):
            play_round(duel)
        self.assertResult(play_round(duel, True, True), None, True)

    def test_nobody_cracks(self):
        duel = started()
        for _ in range(7):
            self.assertEqual(play_round(duel).status, "in_progress")
        state = play_round(duel)
        self.assertResult(state, None, True)
        self.assertEqual([len(p.guesses) for p in state.players], [8, 8])

    def test_invalid_input_keeps_the_turn(self):
        duel = Duel("d", HOST)
        duel.join(JOINER)
        self.assertRaisesRegex(InvalidGuess, "secret code", duel.set_secret, "h", [])
        duel.set_secret("h", HOST_CODE)
        duel.set_secret("j", JOINER_CODE)
        self.assertRaises(InvalidGuess, duel.make_guess, "j", ["pink"] * 4)
        state = duel.state()
        self.assertEqual((state.turn, state.player("j").guesses), ("j", ()))

    def race(self, action, arguments):
        barrier = threading.Barrier(len(arguments))
        successes = []

        def run(argument):
            barrier.wait()
            try:
                action(argument)
            except DuelConflict:
                return
            successes.append(argument)

        threads = [threading.Thread(target=run, args=(a,)) for a in arguments]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join()
        return len(successes)

    def test_concurrent_joins(self):
        duel = Duel("d", HOST)
        players = [Player(str(n), "P") for n in range(20)]
        self.assertEqual(self.race(duel.join, players), 1)
        self.assertEqual(len(duel.state().players), 2)

    def test_concurrent_guesses(self):
        duel = started()
        self.assertEqual(
            self.race(lambda guess: duel.make_guess("j", guess), [MISS] * 20), 1)
        self.assertEqual(len(duel.state().player("j").guesses), 1)


if __name__ == "__main__":
    unittest.main()
