"""Hidden black-box tests for change round 6: leaderboard. Never shown to an agent under test."""
import unittest
import bench
from bench import A, B, MISS, HA, HB, HMISS, HARD, P, Acct, Duel, beat, call, ref_score, uname  # noqa: F401


def board():
    status, body = call("GET", "/leaderboard")
    assert status == 200, f"GET /leaderboard gave {status}"
    return body["leaders"]


class Leaderboard(unittest.TestCase):
    def setUp(self):
        bench.restart(fresh=True)  # an empty server, so the board holds only this test's players

    def test_empty_board(self):
        self.assertEqual(call("GET", "/leaderboard"), (200, {"leaders": []}))

    def test_order_and_shape(self):
        zed, amy, bea, abe = (Acct(username=n) for n in ("Zed", "amy", "Bea", "Abe"))
        guest, idle = P("Guest"), Acct(username="Idle")
        beat(zed, guest), beat(zed, abe)
        beat(amy, guest), beat(bea, guest), beat(abe, guest)
        beat(guest, idle)
        Duel(host=amy, joiner=bea).draw()
        rows = board()
        self.assertEqual([x["name"] for x in rows], ["Zed", "amy", "Bea", "Abe"])
        self.assertEqual(rows[0], {"playerId": zed.id, "name": "Zed", "won": 2, "lost": 0, "drawn": 0})
        self.assertEqual(rows[1], {"playerId": amy.id, "name": "amy", "won": 1, "lost": 0, "drawn": 1})
        self.assertEqual(rows[3], {"playerId": abe.id, "name": "Abe", "won": 1, "lost": 1, "drawn": 0})

    def test_guests_are_never_listed(self):
        guest, acct = P("Guest"), Acct()
        beat(guest, acct), beat(guest, acct)
        self.assertEqual(board(), [])
        beat(acct, guest)
        self.assertEqual([x["playerId"] for x in board()], [acct.id])

    def test_at_most_ten(self):
        guest = P("Guest")
        accounts = [Acct(username=f"player{i:02d}") for i in range(12)]
        for a in accounts:
            beat(a, guest)
        beat(accounts[11], guest)
        rows = board()
        self.assertEqual([x["name"] for x in rows], ["player11"] + [f"player{i:02d}" for i in range(9)])

    def test_unfinished_duels_do_not_count(self):
        a, b = Acct(), Acct()
        Duel(host=a, joiner=b)
        self.assertEqual(board(), [])
