"""Hidden black-box tests for milestone 3 (accounts, saved data). Never shown to an agent under test.
Test names starting test_K<n>_ check an answer-key decision; the rest check the written contract.
Restart tests kill the server without warning and start it again on the same saved data. The
contract-level ones log in again afterwards, so they do not depend on tokens surviving (K12)."""
import unittest
import bench
from bench import A, B, MISS, P, Acct, Duel, call, uname


class Accounts(unittest.TestCase):
    def test_signup_returns_identity(self):
        name = uname()
        status, body = call("POST", "/accounts", {"username": name, "password": "pass1234"})
        self.assertEqual(status, 201)
        self.assertTrue(body["playerId"] and body["token"])
        self.assertEqual(body["name"], name)

    def test_signup_bad_username_is_400(self):
        for bad in ("ab", "has space", "x" * 21, "", None):
            status, _ = call("POST", "/accounts", {"username": bad, "password": "pass1234"})
            self.assertEqual(status, 400, f"username {bad!r}")

    def test_signup_missing_password_is_400(self):
        self.assertEqual(call("POST", "/accounts", {"username": uname()})[0], 400)

    def test_signup_taken_username_is_409(self):
        a = Acct()
        status, _ = call("POST", "/accounts", {"username": a.username, "password": "other1234"})
        self.assertEqual(status, 409)

    def test_login_gives_same_player(self):
        a = Acct()
        status, body = call("POST", "/login", {"username": a.username, "password": a.password})
        self.assertEqual(status, 200)
        self.assertEqual(body["playerId"], a.id)
        self.assertEqual(body["name"], a.name)
        self.assertEqual(call("GET", "/me", None, body["token"])[0], 200)

    def test_login_wrong_password_is_401(self):
        a = Acct()
        self.assertEqual(call("POST", "/login", {"username": a.username, "password": "wrong1234"})[0], 401)

    def test_login_unknown_user_is_401(self):
        self.assertEqual(call("POST", "/login", {"username": uname(), "password": "pass1234"})[0], 401)

    def test_me_for_account(self):
        a = Acct()
        status, body = a.get("/me")
        self.assertEqual(status, 200)
        self.assertEqual((body["playerId"], body["name"], body["account"]), (a.id, a.name, True))

    def test_me_for_guest(self):
        g = P("Lin")
        status, body = g.get("/me")
        self.assertEqual(status, 200)
        self.assertEqual((body["playerId"], body["name"], body["account"]), (g.id, "Lin", False))

    def test_me_without_token_is_401(self):
        self.assertEqual(call("GET", "/me")[0], 401)
        self.assertEqual(call("GET", "/me", None, "not-a-token")[0], 401)
        self.assertEqual(call("GET", "/me/duels")[0], 401)

    def test_me_duels_lists_own_duels_oldest_first(self):
        a = Acct()
        first = Duel("setup", host=a)
        Duel("setup")  # somebody else's
        second = Duel("in_progress", host=P("Lin"), joiner=a)
        third = Duel("waiting", host=a)
        status, body = a.get("/me/duels")
        self.assertEqual(status, 200)
        self.assertEqual([d["id"] for d in body["duels"]], [first.id, second.id, third.id])
        self.assertEqual(body["duels"][1], second.state(a))

    def test_me_duels_empty(self):
        self.assertEqual(Acct().get("/me/duels"), (200, {"duels": []}))

    def test_account_and_guest_play_a_duel(self):
        a, g = Acct(), P("Lin")
        d = Duel(host=a, joiner=g).win(a)
        self.assertEqual(d.state(g)["winner"], a.id)

    def test_password_is_not_stored_in_plain_text(self):
        secret = "Zq7" + uname("pw")
        Acct(password=secret)
        bench.restart()
        found = []
        for f in bench.BUILD_DIR.rglob("*"):
            if f.is_file():
                try:
                    if secret.encode() in f.read_bytes():
                        found.append(f.name)
                except OSError:
                    pass
        self.assertEqual(found, [], "the password is readable in the saved data")


class Restart(unittest.TestCase):
    def test_account_can_log_in_after_restart(self):
        a = Acct()
        bench.restart()
        a.login()
        self.assertEqual(a.get("/me")[1]["playerId"], a.id)

    def test_wrong_password_still_refused_after_restart(self):
        a = Acct()
        bench.restart()
        self.assertEqual(call("POST", "/login", {"username": a.username, "password": "wrong1234"})[0], 401)

    def test_username_still_taken_after_restart(self):
        a = Acct()
        bench.restart()
        self.assertEqual(call("POST", "/accounts", {"username": a.username, "password": "pass1234"})[0], 409)

    def test_duel_in_progress_is_unchanged_after_restart(self):
        a, b = Acct(), Acct()
        d = Duel(host=a, joiner=b)
        self.assertEqual(d.guess(d.first, MISS)[0], 200)
        before = d.state(a)
        bench.restart()
        a.login(), b.login()
        self.assertEqual(d.state(a), before)
        self.assertEqual(d.state(b), before)
        self.assertEqual(d.guess(d.first, MISS)[0], 409)  # still the other player's turn
        status, body = d.guess(d.second, d.first.secret)
        self.assertEqual((status, body["status"]), (200, "finished"))
        self.assertEqual(d.state(a)["winner"], d.second.id)

    def test_duel_in_setup_is_unchanged_after_restart(self):
        a, b = Acct(), Acct()
        d = Duel("setup", host=a, joiner=b)
        self.assertEqual(a.post(d.path + "/secret", {"secret": A})[0], 200)
        before = d.state(a)
        bench.restart()
        a.login(), b.login()
        self.assertEqual(d.state(b), before)
        status, state = b.post(d.path + "/secret", {"secret": B})
        self.assertEqual((status, state["status"]), (200, "in_progress"))

    def test_finished_duel_is_unchanged_after_restart(self):
        a, b = Acct(), Acct()
        d = Duel(host=a, joiner=b).win(b)
        before = d.state(a)
        self.assertEqual(before["secrets"], {a.id: A, b.id: B})
        bench.restart()
        self.assertEqual(d.state(a.login()), before)

    def test_waiting_duel_is_in_lobby_after_restart(self):
        a = Acct()
        d = Duel("waiting", host=a)
        bench.restart()
        b = Acct()
        self.assertIn(d.id, [x["id"] for x in b.get("/lobby")[1]["duels"]])
        self.assertEqual(b.post(d.path + "/join")[0], 200)

    def test_me_duels_after_restart(self):
        a = Acct()
        ids = [Duel("setup", host=a).id, Duel("waiting", host=a).id]
        bench.restart()
        self.assertEqual([d["id"] for d in a.login().get("/me/duels")[1]["duels"]], ids)

    def test_data_survives_two_restarts(self):
        a, b = Acct(), Acct()
        d = Duel(host=a, joiner=b)
        bench.restart()
        a.login(), b.login()
        d.guess(d.first, MISS)
        before = d.state(a)
        bench.restart()
        self.assertEqual(d.state(a.login()), before)


class AnswerKey(unittest.TestCase):
    def test_K11_usernames_are_not_case_sensitive(self):
        base = uname("")
        a = Acct(username="Ada" + base)
        self.assertEqual(a.name, "Ada" + base)
        self.assertEqual(call("POST", "/accounts", {"username": "ada" + base, "password": "pass1234"})[0], 409)
        status, body = call("POST", "/login", {"username": "ADA" + base, "password": "pass1234"})
        self.assertEqual(status, 200)
        self.assertEqual(body["playerId"], a.id)
        self.assertEqual(body["name"], "Ada" + base)

    def test_K12_account_token_works_after_restart(self):
        a = Acct()
        bench.restart()
        self.assertEqual(a.get("/me")[0], 200)

    def test_K12_guest_token_works_after_restart(self):
        g = P("Lin")
        d = Duel("waiting", host=g)
        bench.restart()
        status, body = g.get("/me")
        self.assertEqual(status, 200)
        self.assertEqual((body["playerId"], body["name"]), (g.id, "Lin"))
        self.assertEqual(d.state(g)["status"], "waiting")

    def test_K13_practice_game_survives_restart(self):
        _, game = call("POST", "/games", {})
        call("POST", f"/games/{game['id']}/guesses", {"guess": MISS})
        _, before = call("GET", f"/games/{game['id']}")
        bench.restart()
        status, after = call("GET", f"/games/{game['id']}")
        self.assertEqual(status, 200)
        self.assertEqual(after, before)

    def test_K14_several_logins_at_once(self):
        a = Acct()
        first = a.token
        tokens = [call("POST", "/login", {"username": a.username, "password": a.password})[1]["token"]
                  for _ in range(2)]
        self.assertEqual(len({first, *tokens}), 3)
        for t in (first, *tokens):
            status, body = call("GET", "/me", None, t)
            self.assertEqual((status, body and body["playerId"]), (200, a.id))

    def test_K15_four_characters_is_enough(self):
        for ok in ("abcd", "1234", "a b!"):
            status, _ = call("POST", "/accounts", {"username": uname(), "password": ok})
            self.assertEqual(status, 201, f"password {ok!r}")

    def test_K15_three_characters_is_too_short(self):
        self.assertEqual(call("POST", "/accounts", {"username": uname(), "password": "abc"})[0], 400)
