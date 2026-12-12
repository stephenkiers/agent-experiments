"""Hidden black-box tests for change round 9: practice games that belong to a player. Never shown to an agent under test."""
import unittest
import bench
from bench import A, B, MISS, HA, HB, HMISS, HARD, P, Acct, Duel, beat, call, ref_score, uname  # noqa: F401


class Owned(unittest.TestCase):
    def test_game_made_with_a_token_has_an_owner(self):
        for p in (P(), Acct()):
            status, game = p.post("/games")
            self.assertEqual((status, game["owner"]), (201, p.id))
            self.assertEqual(p.get(f"/games/{game['id']}")[1]["owner"], p.id)

    def test_anonymous_game_has_no_owner_and_is_open(self):
        status, game = call("POST", "/games", {})
        self.assertEqual((status, game["owner"]), (201, None))
        path = f"/games/{game['id']}"
        self.assertEqual(call("GET", path)[0], 200)
        self.assertEqual(P().get(path)[0], 200)
        self.assertEqual(P().post(path + "/guesses", {"guess": MISS})[0], 200)
        self.assertEqual(call("POST", path + "/hint", {})[0], 200)

    def test_invalid_token_on_create_is_401(self):
        self.assertEqual(call("POST", "/games", {}, "not-a-token")[0], 401)

    def test_owned_game_is_closed_to_others(self):
        owner, other = P("Ada"), P("Grace")
        _, game = owner.post("/games")
        path = f"/games/{game['id']}"
        self.assertEqual(other.get(path)[0], 403)
        self.assertEqual(other.post(path + "/guesses", {"guess": MISS})[0], 403)
        self.assertEqual(other.post(path + "/hint")[0], 403)
        self.assertEqual(call("GET", path)[0], 401)
        self.assertEqual(call("POST", path + "/guesses", {"guess": MISS})[0], 401)
        self.assertEqual(call("POST", path + "/hint", {})[0], 401)
        state = owner.get(path)[1]
        self.assertEqual((state["guessesLeft"], state["guesses"], state["hints"]), (8, [], []))

    def test_owner_can_play(self):
        owner = P()
        _, game = owner.post("/games", {"difficulty": "hard"})
        path = f"/games/{game['id']}"
        self.assertEqual(owner.post(path + "/guesses", {"guess": HMISS})[0], 200)
        self.assertEqual(owner.post(path + "/hint")[0], 200)
        self.assertEqual(owner.get(path)[1]["guessesLeft"], 8)

    def test_me_games_lists_own_games_oldest_first(self):
        a, b = P("Ada"), P("Grace")
        first = a.post("/games")[1]["id"]
        b.post("/games"), call("POST", "/games", {})
        second = a.post("/games", {"difficulty": "hard"})[1]["id"]
        a.post(f"/games/{first}/guesses", {"guess": MISS})
        status, body = a.get("/me/games")
        self.assertEqual(status, 200)
        self.assertEqual([g["id"] for g in body["games"]], [first, second])
        self.assertEqual(body["games"][0], a.get(f"/games/{first}")[1])
        self.assertEqual(len(b.get("/me/games")[1]["games"]), 1)

    def test_me_games_empty_and_401(self):
        self.assertEqual(P().get("/me/games"), (200, {"games": []}))
        self.assertEqual(call("GET", "/me/games")[0], 401)
