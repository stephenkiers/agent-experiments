"""Hidden black-box tests for change round 7: log out. Never shown to an agent under test."""
import unittest
import bench
from bench import A, B, MISS, HA, HB, HMISS, HARD, P, Acct, Duel, beat, call, ref_score, uname  # noqa: F401


class Logout(unittest.TestCase):
    def test_logout_ends_the_token(self):
        a = Acct()
        self.assertEqual(a.post("/logout"), (200, {"ok": True}))
        self.assertEqual(a.get("/me")[0], 401)
        self.assertEqual(a.get("/lobby")[0], 401)
        self.assertEqual(a.post("/duels")[0], 401)
        self.assertEqual(a.post("/logout")[0], 401)

    def test_other_tokens_keep_working(self):
        a = Acct()
        first = a.token
        a.login()
        self.assertEqual(call("POST", "/logout", {}, first)[0], 200)
        self.assertEqual(call("GET", "/me", None, first)[0], 401)
        self.assertEqual(a.get("/me")[0], 200)

    def test_login_again_after_logout(self):
        a = Acct()
        old = a.token
        a.post("/logout")
        a.login()
        self.assertNotEqual(a.token, old)
        self.assertEqual(a.get("/me")[1]["playerId"], a.id)
        self.assertEqual(call("GET", "/me", None, old)[0], 401)

    def test_duels_are_kept(self):
        a = Acct()
        d = Duel(host=a)
        a.post("/logout")
        a.login()
        self.assertEqual(d.state(a)["status"], "in_progress")

    def test_guest_can_log_out(self):
        g, other = P("Lin"), P("Sam")
        self.assertEqual(g.post("/logout")[0], 200)
        self.assertEqual(g.get("/me")[0], 401)
        self.assertEqual(other.get("/me")[0], 200)

    def test_logout_without_token_is_401(self):
        self.assertEqual(call("POST", "/logout", {})[0], 401)
        self.assertEqual(call("POST", "/logout", {}, "not-a-token")[0], 401)
