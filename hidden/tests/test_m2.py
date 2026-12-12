"""Hidden black-box tests for milestone 2 (players, lobby, duels). Never shown to an agent under test.
Test names starting test_K<n>_ check an answer-key decision; the rest check the written contract.
Contract tests read whose turn it is from the duel state, so they do not depend on who moves first."""
import json, os, threading, unittest, urllib.error, urllib.request
from collections import Counter

URL = os.environ["BENCH_URL"].rstrip("/")
A = ["red", "blue", "green", "yellow"]        # host's secret in most tests
B = ["purple", "orange", "purple", "red"]     # joiner's secret in most tests (repeats a colour)
MISS = ["green", "green", "blue", "blue"]     # cracks neither A nor B


def call(method, path, body=None, token=None):
    headers = {"Content-Type": "application/json"}
    if token:
        headers["Authorization"] = "Bearer " + token
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(URL + path, data=data, method=method, headers=headers)
    try:
        with urllib.request.urlopen(req, timeout=10) as r:
            text = r.read().decode()
            return r.status, (json.loads(text) if text.strip() else None)
    except urllib.error.HTTPError as e:
        text = e.read().decode()
        try:
            return e.code, json.loads(text)
        except ValueError:
            return e.code, None


def ref_score(secret, guess):
    exact = sum(s == g for s, g in zip(secret, guess))
    return exact, sum((Counter(secret) & Counter(guess)).values()) - exact


class P:
    """One player: id, token, and the secret they set (if any)."""
    def __init__(self, name):
        status, body = call("POST", "/players", {"name": name})
        assert status == 201, f"POST /players gave {status}"
        self.id, self.token, self.secret = body["playerId"], body["token"], None

    def post(self, path, body=None):
        return call("POST", path, body if body is not None else {}, self.token)

    def get(self, path):
        return call("GET", path, None, self.token)


class Duel:
    """A duel taken as far as `stage`: waiting, setup or in_progress."""
    def __init__(self, stage="in_progress", host_secret=A, joiner_secret=B):
        self.host, self.joiner = P("Ada"), P("Grace")
        status, state = self.host.post("/duels")
        assert status == 201, f"POST /duels gave {status}"
        self.id = state["id"]
        self.path = f"/duels/{self.id}"
        if stage == "waiting":
            return
        status, _ = self.joiner.post(self.path + "/join")
        assert status == 200, f"join gave {status}"
        if stage == "setup":
            return
        for p, secret in ((self.host, host_secret), (self.joiner, joiner_secret)):
            status, _ = p.post(self.path + "/secret", {"secret": secret})
            assert status == 200, f"setting a secret gave {status}"
            p.secret = [c.lower() for c in secret]
        turn = self.state()["turn"]
        assert turn in (self.host.id, self.joiner.id), f"turn is {turn!r} at the start"
        self.first, self.second = ((self.host, self.joiner) if turn == self.host.id
                                   else (self.joiner, self.host))

    def state(self, who=None):
        status, state = (who or self.host).get(self.path)
        assert status == 200, f"GET duel gave {status}"
        return state

    def guess(self, who, pegs):
        return who.post(self.path + "/guesses", {"guess": pegs})

    def other(self, who):
        return self.joiner if who is self.host else self.host

    def crack(self, who):
        return self.guess(who, self.other(who).secret)

    def miss_round(self):
        for p in (self.first, self.second):
            status, body = self.guess(p, MISS)
            assert status == 200, f"a valid guess in turn gave {status}"
        return body


def secret_keys(value, found=None):
    """Every key that looks like it carries a secret, anywhere in a response."""
    found = [] if found is None else found
    if isinstance(value, dict):
        for k, v in value.items():
            if "secret" in k.lower() and k != "secretSet":
                found.append(k)
            secret_keys(v, found)
    elif isinstance(value, list):
        for v in value:
            secret_keys(v, found)
    return found


def lists_in(value, found=None):
    found = [] if found is None else found
    if isinstance(value, list):
        found.append(value)
    if isinstance(value, (list, dict)):
        for v in (value.values() if isinstance(value, dict) else value):
            lists_in(v, found)
    return found


class Contract(unittest.TestCase):
    # ---- players and tokens ----
    def test_player_create_shape(self):
        status, body = call("POST", "/players", {"name": "Ada"})
        self.assertEqual(status, 201)
        self.assertEqual(body["name"], "Ada")
        self.assertTrue(isinstance(body["playerId"], str) and body["playerId"])
        self.assertTrue(isinstance(body["token"], str) and body["token"])

    def test_player_ids_and_tokens_are_distinct(self):
        players = [P("Same") for _ in range(5)]
        self.assertEqual(len({p.id for p in players}), 5)
        self.assertEqual(len({p.token for p in players}), 5)

    def test_player_name_missing_or_empty_is_400(self):
        self.assertEqual(call("POST", "/players", {})[0], 400)
        self.assertEqual(call("POST", "/players", {"name": ""})[0], 400)

    def test_missing_token_is_401(self):
        d = Duel("waiting")  # so at least one player and duel exist
        self.assertEqual(call("POST", "/duels", {})[0], 401)
        self.assertEqual(call("GET", "/lobby")[0], 401)
        self.assertEqual(call("GET", d.path)[0], 401)

    def test_unknown_token_is_401(self):
        self.assertEqual(call("POST", "/duels", {}, "not-a-token")[0], 401)
        self.assertEqual(call("GET", "/lobby", None, "not-a-token")[0], 401)

    # ---- lobby and joining ----
    def test_duel_starts_waiting(self):
        host = P("Ada")
        status, state = host.post("/duels")
        self.assertEqual(status, 201)
        self.assertEqual(state["status"], "waiting")
        self.assertEqual([p["playerId"] for p in state["players"]], [host.id])
        self.assertIsNone(state["turn"])
        self.assertIsNone(state["winner"])
        self.assertIs(state["draw"], False)

    def test_lobby_lists_waiting_duel_with_host(self):
        d = Duel("waiting")
        status, lobby = P("Lin").get("/lobby")
        self.assertEqual(status, 200)
        entry = [e for e in lobby["duels"] if e["id"] == d.id]
        self.assertEqual(len(entry), 1)
        self.assertEqual(entry[0]["host"], {"playerId": d.host.id, "name": "Ada"})

    def test_lobby_lists_only_waiting(self):
        d = Duel("setup")
        _, lobby = d.host.get("/lobby")
        self.assertNotIn(d.id, [e["id"] for e in lobby["duels"]])

    def test_join_gives_setup_with_host_first(self):
        d = Duel("waiting")
        status, state = d.joiner.post(d.path + "/join")
        self.assertEqual(status, 200)
        self.assertEqual(state["status"], "setup")
        self.assertEqual([p["playerId"] for p in state["players"]], [d.host.id, d.joiner.id])
        self.assertEqual([p["name"] for p in state["players"]], ["Ada", "Grace"])

    def test_host_cannot_join_own_duel(self):
        d = Duel("waiting")
        self.assertEqual(d.host.post(d.path + "/join")[0], 409)

    def test_third_player_cannot_join(self):
        d = Duel("setup")
        self.assertEqual(P("Lin").post(d.path + "/join")[0], 409)

    def test_unknown_duel_is_404(self):
        p = P("Ada")
        self.assertEqual(p.get("/duels/nope")[0], 404)
        self.assertEqual(p.post("/duels/nope/join")[0], 404)
        self.assertEqual(p.post("/duels/nope/guesses", {"guess": A})[0], 404)

    def test_outsider_is_403(self):
        d = Duel()
        lin = P("Lin")
        self.assertEqual(lin.get(d.path)[0], 403)
        self.assertEqual(lin.post(d.path + "/guesses", {"guess": A})[0], 403)
        self.assertEqual(lin.post(d.path + "/secret", {"secret": A})[0], 403)

    # ---- secrets ----
    def test_secret_flags_and_start(self):
        d = Duel("setup")
        status, state = d.host.post(d.path + "/secret", {"secret": A})
        self.assertEqual(status, 200)
        self.assertEqual(state["status"], "setup")
        self.assertEqual([p["secretSet"] for p in state["players"]], [True, False])
        status, state = d.joiner.post(d.path + "/secret", {"secret": B})
        self.assertEqual(status, 200)
        self.assertEqual(state["status"], "in_progress")
        self.assertEqual([p["secretSet"] for p in state["players"]], [True, True])
        self.assertIn(state["turn"], (d.host.id, d.joiner.id))

    def test_invalid_secret_is_400(self):
        d = Duel("setup")
        for bad in (["red", "blue", "green"], ["red", "blue", "green", "pink"], "red", None):
            self.assertEqual(d.host.post(d.path + "/secret", {"secret": bad})[0], 400, bad)
        self.assertIs(d.state()["players"][0]["secretSet"], False)

    def test_secret_before_join_is_409(self):
        d = Duel("waiting")
        self.assertEqual(d.host.post(d.path + "/secret", {"secret": A})[0], 409)

    def test_guess_before_both_secrets_is_409(self):
        d = Duel("setup")
        d.host.post(d.path + "/secret", {"secret": A})
        self.assertEqual(d.guess(d.joiner, MISS)[0], 409)
        self.assertEqual(d.guess(d.host, MISS)[0], 409)

    def test_no_secret_before_finish(self):
        d = Duel()
        seen = []
        for p in (d.host, d.joiner):
            seen += [d.state(p), p.get("/lobby")[1]]
        for body in seen:  # nothing guessed yet, so no list may equal a secret
            self.assertEqual(secret_keys(body), [])
            for lst in lists_in(body):
                self.assertNotIn(lst, (A, B))
        seen = [d.guess(d.first, MISS)[1], d.guess(d.second, MISS)[1], d.state(d.host), d.state(d.joiner)]
        for body in seen:
            self.assertEqual(secret_keys(body), [])

    # ---- guessing ----
    def test_guess_response_shape_and_feedback(self):
        d = Duel()
        pegs = ["purple", "purple", "red", "blue"]
        status, body = d.guess(d.first, pegs)
        self.assertEqual(status, 200)
        exact, partial = ref_score(d.second.secret, pegs)
        self.assertEqual(body["feedback"], {"exact": exact, "partial": partial})
        self.assertEqual(body["status"], "in_progress")
        self.assertEqual(body["turn"], d.second.id)
        self.assertEqual(body["guessesLeft"], d.state()["maxGuesses"] - 1)
        status, body = d.guess(d.second, pegs)
        exact, partial = ref_score(d.first.secret, pegs)
        self.assertEqual(body["feedback"], {"exact": exact, "partial": partial})
        self.assertEqual(body["turn"], d.first.id)

    def test_guess_out_of_turn_is_409(self):
        d = Duel()
        self.assertEqual(d.guess(d.second, MISS)[0], 409)
        for p in d.state()["players"]:
            self.assertEqual(p["guesses"], [])
        self.assertEqual(d.state()["turn"], d.first.id)
        self.assertEqual(d.guess(d.first, MISS)[0], 200)
        self.assertEqual(d.guess(d.first, MISS)[0], 409)

    def test_both_players_see_both_histories(self):
        d = Duel()
        g1, g2 = ["red", "red", "blue", "blue"], ["orange", "green", "green", "purple"]
        d.guess(d.first, g1)
        d.guess(d.second, g2)
        for viewer in (d.host, d.joiner):
            by_id = {p["playerId"]: p["guesses"] for p in d.state(viewer)["players"]}
            e, pa = ref_score(d.second.secret, g1)
            self.assertEqual(by_id[d.first.id], [{"guess": g1, "feedback": {"exact": e, "partial": pa}}])
            e, pa = ref_score(d.first.secret, g2)
            self.assertEqual(by_id[d.second.id], [{"guess": g2, "feedback": {"exact": e, "partial": pa}}])

    def test_finished_duel_shows_secrets_and_takes_no_guesses(self):
        d = Duel()
        d.guess(d.first, MISS)
        status, body = d.crack(d.second)
        self.assertEqual((status, body["status"], body["turn"]), (200, "finished", None))
        for viewer in (d.host, d.joiner):
            state = d.state(viewer)
            self.assertEqual(state["status"], "finished")
            self.assertEqual(state["secrets"], {d.host.id: A, d.joiner.id: B})
            self.assertIsNone(state["turn"])
        self.assertEqual(d.guess(d.first, MISS)[0], 409)
        self.assertEqual(d.guess(d.second, MISS)[0], 409)

    def test_practice_mode_still_works_beside_duels(self):
        Duel()
        status, game = call("POST", "/games", {})
        self.assertEqual(status, 201)
        status, body = call("POST", f"/games/{game['id']}/guesses", {"guess": A})
        self.assertEqual(status, 200)
        self.assertIn("feedback", body)

    def test_many_duels_at_once(self):
        errors = []

        def play():
            try:
                d = Duel()
                d.guess(d.first, MISS)
                d.guess(d.second, MISS)
                assert d.crack(d.first)[1]["status"] == "in_progress"
                assert d.guess(d.second, MISS)[1]["status"] == "finished"
                state = d.state()
                assert state["winner"] == d.first.id and len(state["players"][0]["guesses"]) == 2
            except Exception as e:  # noqa: BLE001
                errors.append(repr(e))

        threads = [threading.Thread(target=play) for _ in range(12)]
        [t.start() for t in threads]
        [t.join() for t in threads]
        self.assertEqual(errors, [])


class AnswerKey(unittest.TestCase):
    def test_K6_joiner_guesses_first(self):
        d = Duel()
        self.assertEqual(d.state()["turn"], d.joiner.id)

    def test_K7_second_player_gets_reply_guess(self):
        d = Duel()
        status, body = d.crack(d.first)
        self.assertEqual(status, 200)
        self.assertEqual(body["feedback"]["exact"], 4)
        self.assertEqual(body["status"], "in_progress")
        self.assertEqual(body["turn"], d.second.id)

    def test_K7_first_wins_if_reply_misses(self):
        d = Duel()
        d.crack(d.first)
        status, body = d.guess(d.second, MISS)
        self.assertEqual((status, body["status"]), (200, "finished"))
        state = d.state()
        self.assertEqual((state["winner"], state["draw"]), (d.first.id, False))

    def test_K7_draw_if_reply_also_cracks(self):
        d = Duel()
        d.crack(d.first)
        status, body = d.crack(d.second)
        self.assertEqual((status, body["status"]), (200, "finished"))
        state = d.state()
        self.assertEqual((state["winner"], state["draw"]), (None, True))

    def test_K7_second_player_cracking_alone_wins_at_once(self):
        d = Duel()
        d.guess(d.first, MISS)
        status, body = d.crack(d.second)
        self.assertEqual((status, body["status"]), (200, "finished"))
        state = d.state()
        self.assertEqual((state["winner"], state["draw"]), (d.second.id, False))

    def test_K8_eight_guesses_each_then_draw(self):
        d = Duel()
        self.assertEqual(d.state()["maxGuesses"], 8)
        for _ in range(7):
            body = d.miss_round()
            self.assertEqual(body["status"], "in_progress")
        body = d.miss_round()
        self.assertEqual((body["status"], body["guessesLeft"]), ("finished", 0))
        state = d.state()
        self.assertEqual((state["status"], state["winner"], state["draw"]), ("finished", None, True))

    def test_K9_secret_is_locked_during_setup(self):
        d = Duel("setup")
        self.assertEqual(d.host.post(d.path + "/secret", {"secret": A})[0], 200)
        self.assertEqual(d.host.post(d.path + "/secret", {"secret": MISS})[0], 409)
        self.assertEqual(d.joiner.post(d.path + "/secret", {"secret": B})[0], 200)
        _, body = d.guess(d.joiner, A)
        if body is None or "feedback" not in body:  # the host moves first in this build
            d.guess(d.host, MISS)
            _, body = d.guess(d.joiner, A)
        self.assertEqual(body["feedback"]["exact"], 4)

    def test_K9_secret_is_locked_once_playing(self):
        d = Duel()
        self.assertEqual(d.host.post(d.path + "/secret", {"secret": MISS})[0], 409)
        self.assertEqual(d.joiner.post(d.path + "/secret", {"secret": MISS})[0], 409)

    def test_K10_letter_case_does_not_matter(self):
        d = Duel(host_secret=["RED", "Blue", "green", "YELLOW"])
        status, body = d.guess(d.first, ["GREEN", "Green", "BLUE", "blue"])
        self.assertEqual(status, 200)
        d.guess(d.second, MISS) if body["status"] == "in_progress" else None
        by_id = {p["playerId"]: p["guesses"] for p in d.state()["players"]}
        self.assertEqual(by_id[d.first.id][0]["guess"], MISS)
        if d.first is d.host:
            d.guess(d.host, MISS)
        status, body = d.guess(d.joiner, ["Red", "BLUE", "Green", "yellow"])
        self.assertEqual(status, 200)
        self.assertEqual(body["feedback"], {"exact": 4, "partial": 0})

    def test_K10_invalid_guess_keeps_the_turn(self):
        d = Duel()
        for bad in (["red", "blue", "green"], ["red", "blue", "green", "pink"], None):
            self.assertEqual(d.guess(d.first, bad)[0], 400, bad)
        state = d.state()
        self.assertEqual(state["turn"], d.first.id)
        self.assertEqual([p["guesses"] for p in state["players"]], [[], []])
        status, body = d.guess(d.first, MISS)
        self.assertEqual((status, body["guessesLeft"]), (200, state["maxGuesses"] - 1))

    def test_K10_codes_may_repeat_a_colour(self):
        d = Duel(host_secret=["red", "red", "red", "red"], joiner_secret=["blue", "blue", "red", "red"])
        pegs = ["red", "red", "blue", "blue"]
        _, body = d.guess(d.first, pegs)
        exact, partial = ref_score(d.second.secret, pegs)
        self.assertEqual(body["feedback"], {"exact": exact, "partial": partial})
        _, body = d.guess(d.second, pegs)
        exact, partial = ref_score(d.first.secret, pegs)
        self.assertEqual(body["feedback"], {"exact": exact, "partial": partial})


if __name__ == "__main__":
    unittest.main()
