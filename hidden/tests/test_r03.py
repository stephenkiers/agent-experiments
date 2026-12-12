"""Hidden black-box tests for change round 3: giving up a duel. Never shown to an agent under test."""
import unittest
import bench
from bench import A, B, MISS, HA, HB, HMISS, HARD, P, Acct, Duel, beat, call, ref_score, uname  # noqa: F401


class Forfeit(unittest.TestCase):
    def test_forfeit_in_progress(self):
        d = Duel()
        self.assertIsNone(d.state()["forfeitedBy"])
        d.guess(d.first, MISS)
        status, state = d.first.post(d.path + "/forfeit")  # not their turn: still allowed
        self.assertEqual(status, 200)
        self.assertEqual((state["status"], state["winner"], state["draw"], state["turn"], state["forfeitedBy"]),
                         ("finished", d.second.id, False, None, d.first.id))
        self.assertEqual(state["secrets"], {d.host.id: A, d.joiner.id: B})
        self.assertEqual(d.state(d.second), state)

    def test_forfeit_on_own_turn(self):
        d = Duel()
        status, state = d.first.post(d.path + "/forfeit")
        self.assertEqual((status, state["winner"], state["forfeitedBy"]), (200, d.second.id, d.first.id))

    def test_forfeit_during_setup(self):
        d = Duel("setup")
        d.host.post(d.path + "/secret", {"secret": A})
        status, state = d.host.post(d.path + "/forfeit")
        self.assertEqual(status, 200)
        self.assertEqual((state["status"], state["winner"], state["forfeitedBy"]),
                         ("finished", d.joiner.id, d.host.id))
        self.assertEqual(state["secrets"], {d.host.id: A})

    def test_forfeit_during_setup_with_no_secrets(self):
        d = Duel("setup")
        status, state = d.joiner.post(d.path + "/forfeit")
        self.assertEqual((status, state["winner"], state["secrets"]), (200, d.host.id, {}))

    def test_no_forfeit_while_waiting(self):
        d = Duel("waiting")
        self.assertEqual(d.host.post(d.path + "/forfeit")[0], 409)
        self.assertEqual(d.state()["status"], "waiting")

    def test_no_forfeit_when_finished(self):
        d = Duel()
        d.win(d.host)
        self.assertEqual(d.joiner.post(d.path + "/forfeit")[0], 409)
        state = d.state()
        self.assertEqual((state["winner"], state["forfeitedBy"]), (d.host.id, None))

    def test_no_moves_after_forfeit(self):
        d = Duel()
        d.second.post(d.path + "/forfeit")
        self.assertEqual(d.guess(d.first, MISS)[0], 409)
        self.assertEqual(d.first.post(d.path + "/forfeit")[0], 409)

    def test_forfeit_errors(self):
        d = Duel()
        self.assertEqual(P().post(d.path + "/forfeit")[0], 403)
        self.assertEqual(P().post("/duels/no-such-duel/forfeit")[0], 404)
        self.assertEqual(call("POST", d.path + "/forfeit", {})[0], 401)
        self.assertEqual(d.state()["status"], "in_progress")
