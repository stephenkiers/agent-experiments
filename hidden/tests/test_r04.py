"""Hidden black-box tests for change round 4: rematch. Never shown to an agent under test."""
import unittest
import bench
from bench import A, B, MISS, HA, HB, HMISS, HARD, P, Acct, Duel, beat, call, ref_score, uname  # noqa: F401


def finished(**kw):
    d = Duel(**kw)
    return d.win(d.host, miss=HMISS if kw else MISS)


class Rematch(unittest.TestCase):
    def test_rematch_makes_a_new_duel_with_roles_swapped(self):
        d = finished()
        self.assertIsNone(d.state()["rematchId"])
        status, new = d.host.post(d.path + "/rematch")
        self.assertEqual(status, 201)
        self.assertNotEqual(new["id"], d.id)
        self.assertEqual(new["status"], "setup")
        self.assertEqual([p["playerId"] for p in new["players"]], [d.joiner.id, d.host.id])
        self.assertEqual([p["secretSet"] for p in new["players"]], [False, False])
        self.assertEqual((new["winner"], new["draw"], new["rematchId"]), (None, False, None))
        self.assertEqual(d.state()["rematchId"], new["id"])

    def test_second_call_gives_the_same_duel(self):
        d = finished()
        _, new = d.joiner.post(d.path + "/rematch")
        for who in (d.host, d.joiner):
            status, again = who.post(d.path + "/rematch")
            self.assertEqual((status, again["id"]), (200, new["id"]))

    def test_rematch_keeps_the_difficulty(self):
        d = finished(options={"difficulty": "hard"}, secrets=(HA, HB))
        _, new = d.host.post(d.path + "/rematch")
        self.assertEqual((new["difficulty"], new["maxGuesses"]), ("hard", 10))

    def test_rematch_is_not_in_the_lobby(self):
        d = finished()
        _, new = d.host.post(d.path + "/rematch")
        self.assertNotIn(new["id"], [x["id"] for x in P().get("/lobby")[1]["duels"]])

    def test_rematch_can_be_played_and_rematched(self):
        d = finished()
        _, new = d.host.post(d.path + "/rematch")
        r = Duel.__new__(Duel)
        r.host, r.joiner = d.joiner, d.host
        r.adopt(new["id"], "in_progress")
        r.win(r.joiner)
        self.assertEqual(r.state()["winner"], d.host.id)
        status, third = r.host.post(r.path + "/rematch")
        self.assertEqual(status, 201)
        self.assertNotIn(third["id"], (d.id, r.id))
        self.assertEqual([p["playerId"] for p in third["players"]], [d.host.id, d.joiner.id])

    def test_rematch_after_a_draw(self):
        d = Duel().draw()
        self.assertEqual(d.host.post(d.path + "/rematch")[0], 201)

    def test_no_rematch_before_the_end(self):
        for stage in ("waiting", "setup", "in_progress"):
            d = Duel(stage)
            self.assertEqual(d.host.post(d.path + "/rematch")[0], 409, stage)
            self.assertIsNone(d.state()["rematchId"])

    def test_rematch_errors(self):
        d = finished()
        self.assertEqual(P().post(d.path + "/rematch")[0], 403)
        self.assertEqual(P().post("/duels/no-such-duel/rematch")[0], 404)
        self.assertEqual(call("POST", d.path + "/rematch", {})[0], 401)
        self.assertIsNone(d.state()["rematchId"])
