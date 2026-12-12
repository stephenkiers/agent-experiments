"""Hidden black-box tests for change round 10: deleting an account. Never shown to an agent under test."""
import unittest
import bench
from bench import A, B, MISS, HA, HB, HMISS, HARD, P, Acct, Duel, beat, call, ref_score, uname  # noqa: F401

GONE = "deleted player"


def delete(acct, password=None):
    return acct.post("/me/delete", {"password": password or acct.password})


class Delete(unittest.TestCase):
    def test_delete_ends_tokens_and_login(self):
        a = Acct()
        first = a.token
        a.login()
        self.assertEqual(delete(a), (200, {"ok": True}))
        for t in (first, a.token):
            self.assertEqual(call("GET", "/me", None, t)[0], 401)
        self.assertEqual(call("POST", "/login", {"username": a.username, "password": a.password})[0], 401)

    def test_username_is_free_again(self):
        a = Acct()
        delete(a)
        status, body = call("POST", "/accounts", {"username": a.username, "password": "other1234"})
        self.assertEqual(status, 201)
        self.assertNotEqual(body["playerId"], a.id)
        self.assertEqual(call("GET", "/me/duels", None, body["token"]), (200, {"duels": []}))

    def test_wrong_password_changes_nothing(self):
        a = Acct()
        self.assertEqual(delete(a, "wrong1234")[0], 403)
        self.assertEqual(a.post("/me/delete", {})[0], 403)
        self.assertEqual(a.get("/me")[0], 200)
        a.login()

    def test_guest_and_missing_token(self):
        g = P()
        self.assertEqual(g.post("/me/delete", {"password": "pass1234"})[0], 409)
        self.assertEqual(g.get("/me")[0], 200)
        self.assertEqual(call("POST", "/me/delete", {"password": "pass1234"})[0], 401)

    def test_waiting_duel_is_removed(self):
        a, other = Acct(), P()
        d = Duel("waiting", host=a)
        delete(a)
        self.assertNotIn(d.id, [x["id"] for x in other.get("/lobby")[1]["duels"]])
        self.assertEqual(other.get(d.path)[0], 404)
        self.assertEqual(other.post(d.path + "/join")[0], 404)

    def test_duel_in_progress_is_forfeited(self):
        a, other = Acct(), P("Grace")
        d = Duel(host=a, joiner=other)
        delete(a)
        state = d.state(other)
        self.assertEqual((state["status"], state["winner"], state["forfeitedBy"], state["draw"]),
                         ("finished", other.id, a.id, False))
        self.assertEqual([(p["playerId"], p["name"]) for p in state["players"]],
                         [(a.id, GONE), (other.id, "Grace")])
        self.assertEqual(d.guess(other, MISS)[0], 409)

    def test_duel_in_setup_is_forfeited(self):
        a, other = Acct(), P("Grace")
        d = Duel("setup", host=other, joiner=a)
        delete(a)
        state = d.state(other)
        self.assertEqual((state["status"], state["winner"], state["forfeitedBy"]), ("finished", other.id, a.id))

    def test_finished_duel_stays_with_name_removed(self):
        a, other = Acct(), P("Grace")
        d = beat(a, other)
        delete(a)
        state = d.state(other)
        self.assertEqual((state["status"], state["winner"], state["forfeitedBy"]), ("finished", a.id, None))
        self.assertEqual(state["players"][0]["name"], GONE)
        self.assertEqual(other.get("/me/duels")[1]["duels"][0]["players"][0]["name"], GONE)

    def test_other_players_statistics_keep_the_duels(self):
        a, other = Acct(), P("Grace")
        beat(a, other), beat(other, a)
        Duel(host=a, joiner=other)
        delete(a)
        _, s = other.get(f"/players/{other.id}/stats")
        self.assertEqual((s["played"], s["won"], s["lost"], s["drawn"]), (3, 2, 1, 0))
        self.assertEqual(other.get(f"/players/{a.id}/stats")[0], 404)

    def test_deleted_player_leaves_the_leaderboard(self):
        bench.restart(fresh=True)
        a, b, guest = Acct(), Acct(), P()
        beat(a, guest), beat(a, guest), beat(b, guest)
        self.assertEqual([x["playerId"] for x in call("GET", "/leaderboard")[1]["leaders"]], [a.id, b.id])
        delete(a)
        self.assertEqual([x["playerId"] for x in call("GET", "/leaderboard")[1]["leaders"]], [b.id])

    def test_delete_survives_a_restart(self):
        a, other = Acct(), Acct()
        d = Duel(host=a, joiner=other)
        delete(a)
        bench.restart()
        self.assertEqual(call("POST", "/login", {"username": a.username, "password": a.password})[0], 401)
        state = d.state(other.login())
        self.assertEqual((state["status"], state["winner"], state["players"][0]["name"]),
                         ("finished", other.id, GONE))
