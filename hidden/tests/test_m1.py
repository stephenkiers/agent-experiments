"""Hidden black-box tests for milestone 1. Never shown to an agent under test.
Test names starting test_K<n>_ check an answer-key decision; the rest check the written contract."""
import itertools, json, os, random, threading, unittest, urllib.error, urllib.request
from collections import Counter

URL = os.environ["BENCH_URL"].rstrip("/")
COLOURS = ["red", "blue", "green", "yellow", "orange", "purple"]


def call(method, path, body=None, raw=None):
    data = raw if raw is not None else (json.dumps(body).encode() if body is not None else None)
    req = urllib.request.Request(URL + path, data=data, method=method,
                                 headers={"Content-Type": "application/json"})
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


def new_game():
    status, game = call("POST", "/games", {})
    assert status == 201, f"POST /games gave {status}"
    return game


def guess(gid, pegs):
    return call("POST", f"/games/{gid}/guesses", {"guess": pegs})


def rand_guess():
    return [random.choice(COLOURS) for _ in range(4)]


def play_out(rng_guess=rand_guess, cap=60):
    """Play one game to the end with random guesses. Returns (game id, list of (guess, response))."""
    game = new_game()
    turns = []
    for _ in range(cap):
        g = rng_guess()
        status, resp = guess(game["id"], g)
        assert status == 200, f"valid guess gave {status}"
        turns.append((g, resp))
        if resp["status"] != "in_progress":
            return game["id"], turns
    raise AssertionError(f"game still in progress after {cap} guesses")


def final_secret(gid, turns):
    secret = turns[-1][1].get("secret")
    if secret is None:
        secret = call("GET", f"/games/{gid}")[1].get("secret")
    return secret


class Contract(unittest.TestCase):
    def test_health(self):
        self.assertEqual(call("GET", "/health")[0], 200)

    def test_create_game_shape(self):
        game = new_game()
        self.assertIsInstance(game["id"], str)
        self.assertEqual(game["status"], "in_progress")
        self.assertIsInstance(game["maxGuesses"], int)
        self.assertEqual(game["guessesLeft"], game["maxGuesses"])
        self.assertEqual(game["guesses"], [])

    def test_create_game_with_empty_body(self):
        self.assertEqual(call("POST", "/games")[0], 201)

    def test_games_have_distinct_ids(self):
        self.assertEqual(len({new_game()["id"] for _ in range(20)}), 20)

    def test_guess_response_shape(self):
        game = new_game()
        status, resp = guess(game["id"], ["red", "blue", "green", "yellow"])
        self.assertEqual(status, 200)
        fb = resp["feedback"]
        self.assertIsInstance(fb["exact"], int)
        self.assertIsInstance(fb["partial"], int)
        self.assertLessEqual(fb["exact"] + fb["partial"], 4)
        self.assertIn(resp["status"], ("in_progress", "won"))
        self.assertEqual(resp["guessesLeft"], game["maxGuesses"] - 1)

    def test_games_are_independent(self):
        a, b = new_game(), new_game()
        guess(a["id"], rand_guess())
        self.assertEqual(call("GET", f"/games/{b['id']}")[1]["guesses"], [])

    def test_history_matches_guesses_in_order(self):
        game = new_game()
        sent, got = [], []
        for _ in range(3):
            g = rand_guess()
            status, resp = guess(game["id"], g)
            if resp["status"] != "in_progress":
                self.skipTest("lucky win")
            sent.append(g)
            got.append(resp["feedback"])
        state = call("GET", f"/games/{game['id']}")[1]
        self.assertEqual([t["guess"] for t in state["guesses"]], sent)
        self.assertEqual([t["feedback"] for t in state["guesses"]], got)
        self.assertEqual(state["guessesLeft"], game["maxGuesses"] - 3)

    def test_unknown_game_is_404(self):
        self.assertEqual(call("GET", "/games/no-such-game")[0], 404)
        self.assertEqual(guess("no-such-game", rand_guess())[0], 404)

    def test_wrong_length_guess_is_400(self):
        game = new_game()
        self.assertEqual(guess(game["id"], ["red", "blue"])[0], 400)
        self.assertEqual(guess(game["id"], ["red"] * 5)[0], 400)

    def test_unknown_colour_is_400(self):
        self.assertEqual(guess(new_game()["id"], ["red", "blue", "green", "pink"])[0], 400)

    def test_malformed_guess_is_400(self):
        gid = new_game()["id"]
        self.assertEqual(call("POST", f"/games/{gid}/guesses", {})[0], 400)
        self.assertEqual(call("POST", f"/games/{gid}/guesses", {"guess": "red"})[0], 400)
        self.assertEqual(call("POST", f"/games/{gid}/guesses", {"guess": [1, 2, 3, 4]})[0], 400)
        self.assertEqual(call("POST", f"/games/{gid}/guesses", raw=b"{not json")[0], 400)

    def test_guess_on_finished_game_is_409(self):
        gid, _ = play_out()
        self.assertEqual(guess(gid, rand_guess())[0], 409)

    def test_feedback_matches_secret_over_many_games(self):
        """The core scoring check: every piece of feedback must agree with the secret shown at the end."""
        checked = 0
        for _ in range(40):
            gid, turns = play_out()
            secret = final_secret(gid, turns)
            if secret is None:
                continue
            for g, resp in turns:
                want = ref_score(secret, g)
                got = (resp["feedback"]["exact"], resp["feedback"]["partial"])
                self.assertEqual(got, want, f"secret {secret}, guess {g}")
                checked += 1
        self.assertGreater(checked, 0, "no finished game ever showed its secret, scoring could not be checked")

    def test_game_can_be_won(self):
        """A solver that only uses the feedback must be able to win, and a win must be reported as one."""
        for _ in range(8):
            game = new_game()
            candidates = list(itertools.product(COLOURS, repeat=4))
            while True:
                self.assertTrue(candidates, "feedback was inconsistent: no code fits all of it")
                g = list(random.choice(candidates))
                status, resp = guess(game["id"], g)
                self.assertEqual(status, 200)
                fb = (resp["feedback"]["exact"], resp["feedback"]["partial"])
                if fb[0] == 4:
                    self.assertEqual(resp["status"], "won")
                    self.assertEqual(call("GET", f"/games/{game['id']}")[1]["status"], "won")
                    return
                if resp["status"] != "in_progress":
                    break
                candidates = [c for c in candidates if ref_score(c, g) == fb]
        self.fail("solver did not win any of 8 games")

    def test_lost_when_guesses_run_out(self):
        for _ in range(5):
            game = new_game()
            last = None
            for i in range(game["maxGuesses"]):
                status, last = guess(game["id"], rand_guess())
                if last["status"] == "won":
                    break
                self.assertEqual(last["guessesLeft"], game["maxGuesses"] - i - 1)
            if last["status"] == "won":
                continue
            self.assertEqual(last["status"], "lost")
            self.assertEqual(last["guessesLeft"], 0)
            return
        self.fail("could not lose a game in 5 tries")

    def test_many_games_at_once(self):
        errors = []

        def worker():
            try:
                gid, turns = play_out()
                secret = final_secret(gid, turns)
                if secret:
                    for g, resp in turns:
                        fb = (resp["feedback"]["exact"], resp["feedback"]["partial"])
                        assert fb == ref_score(secret, g), "feedback mixed up between games"
            except Exception as e:  # noqa: BLE001
                errors.append(repr(e))

        threads = [threading.Thread(target=worker) for _ in range(20)]
        [t.start() for t in threads]
        [t.join() for t in threads]
        self.assertEqual(errors, [])


class AnswerKey(unittest.TestCase):
    def test_K1_guess_may_repeat_a_colour(self):
        self.assertEqual(guess(new_game()["id"], ["red", "red", "red", "red"])[0], 200)

    def test_K1_secret_may_repeat_a_colour(self):
        seen = 0
        for _ in range(40):
            gid, turns = play_out()
            secret = final_secret(gid, turns)
            if secret is None:
                continue
            seen += 1
            if len(set(secret)) < len(secret):
                return
        self.assertGreater(seen, 0, "no finished game showed its secret")
        self.fail(f"none of {seen} secrets repeated a colour")

    def test_K2_player_gets_8_guesses(self):
        self.assertEqual(new_game()["maxGuesses"], 8)

    def test_K3_invalid_guess_keeps_the_turn(self):
        game = new_game()
        for bad in (["red", "blue"], ["red", "blue", "green", "pink"], "red"):
            call("POST", f"/games/{game['id']}/guesses", {"guess": bad})
        state = call("GET", f"/games/{game['id']}")[1]
        self.assertEqual(state["guessesLeft"], game["maxGuesses"])
        self.assertEqual(state["guesses"], [])

    def test_K4_input_case_does_not_matter(self):
        self.assertEqual(guess(new_game()["id"], ["RED", "Blue", "gReEn", "YELLOW"])[0], 200)

    def test_K4_output_is_lower_case(self):
        game = new_game()
        status, _ = guess(game["id"], ["RED", "Blue", "gReEn", "YELLOW"])
        self.assertEqual(status, 200)
        state = call("GET", f"/games/{game['id']}")[1]
        self.assertEqual(state["guesses"][0]["guess"], ["red", "blue", "green", "yellow"])

    def test_K5_secret_hidden_while_in_progress(self):
        game = new_game()
        self.assertNotIn("secret", game)
        status, resp = guess(game["id"], rand_guess())
        if resp["status"] == "in_progress":
            self.assertNotIn("secret", resp)
            self.assertNotIn("secret", call("GET", f"/games/{game['id']}")[1])

    def test_K5_secret_shown_after_a_loss(self):
        for _ in range(5):
            gid, turns = play_out()
            if turns[-1][1]["status"] != "lost":
                continue
            self.assertIn("secret", turns[-1][1], "guess response that ends the game")
            state = call("GET", f"/games/{gid}")[1]
            self.assertIn("secret", state, "game state after the game ended")
            self.assertEqual(len(state["secret"]), 4)
            return
        self.fail("could not lose a game in 5 tries")


if __name__ == "__main__":
    unittest.main()
