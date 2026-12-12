"""Hidden black-box tests for change round 1: hard mode. Never shown to an agent under test."""
import unittest
import bench
from bench import A, B, MISS, HA, HB, HMISS, HARD, P, Acct, Duel, beat, call, ref_score, uname  # noqa: F401


def new_game(body=None):
    status, game = call("POST", "/games", body if body is not None else {})
    assert status == 201, f"POST /games gave {status}"
    return game


def guess(game, pegs):
    return call("POST", f"/games/{game['id']}/guesses", {"guess": pegs})


def lost_hard_game():
    """Play a hard game to the end with misses; returns (final state, statuses after each guess)."""
    while True:
        game, statuses = new_game({"difficulty": "hard"}), []
        for _ in range(10):
            status, body = guess(game, HMISS)
            if status != 200:
                break
            statuses.append(body["status"])
            if body["status"] != "in_progress":
                break
        if "won" not in statuses:
            return call("GET", f"/games/{game['id']}")[1], statuses


class HardPractice(unittest.TestCase):
    def test_hard_game_shape(self):
        game = new_game({"difficulty": "hard"})
        self.assertEqual((game["difficulty"], game["maxGuesses"], game["guessesLeft"]), ("hard", 10, 10))

    def test_normal_is_the_default(self):
        for body in ({}, {"difficulty": "normal"}):
            game = new_game(body)
            self.assertEqual((game["difficulty"], game["maxGuesses"], game["guessesLeft"]), ("normal", 8, 8))

    def test_unknown_difficulty_is_400(self):
        self.assertEqual(call("POST", "/games", {"difficulty": "extreme"})[0], 400)
        self.assertEqual(P().post("/duels", {"difficulty": "extreme"})[0], 400)

    def test_hard_guess_takes_five_pegs(self):
        game = new_game({"difficulty": "hard"})
        self.assertEqual(guess(game, MISS)[0], 400)
        status, body = guess(game, HA)
        self.assertEqual((status, body["guessesLeft"]), (200, 9))

    def test_hard_guess_ignores_letter_case(self):
        self.assertEqual(guess(new_game({"difficulty": "hard"}), ["PINK", "White", "red", "RED", "blue"])[0], 200)

    def test_normal_guess_still_takes_four_pegs(self):
        game = new_game()
        self.assertEqual(guess(game, HMISS)[0], 400)
        self.assertEqual(guess(game, MISS)[0], 200)

    def test_new_colours_are_not_valid_in_normal(self):
        game = new_game()
        for colour in ("pink", "white"):
            self.assertEqual(guess(game, ["red", "red", "red", colour])[0], 400)
        self.assertEqual(call("GET", f"/games/{game['id']}")[1]["guessesLeft"], 8)

    def test_hard_game_lasts_ten_guesses(self):
        state, statuses = lost_hard_game()
        self.assertEqual(statuses, ["in_progress"] * 9 + ["lost"])
        self.assertEqual((state["status"], state["guessesLeft"], len(state["secret"])), ("lost", 0, 5))

    def test_hard_feedback_matches_secret(self):
        state, _ = lost_hard_game()
        for g in state["guesses"]:
            self.assertEqual((g["feedback"]["exact"], g["feedback"]["partial"]),
                             ref_score(state["secret"], g["guess"]))

    def test_hard_secrets_use_all_eight_colours(self):
        seen = set()
        for _ in range(12):
            seen.update(lost_hard_game()[0]["secret"])
        self.assertLessEqual(seen, set(HARD))
        self.assertTrue({"pink", "white"} & seen, "no pink or white in 12 hard secrets")


class HardDuel(unittest.TestCase):
    def test_hard_duel_shape(self):
        d = Duel("waiting", options={"difficulty": "hard"})
        state = d.state()
        self.assertEqual((state["difficulty"], state["maxGuesses"]), ("hard", 10))
        entry = [x for x in P().get("/lobby")[1]["duels"] if x["id"] == d.id][0]
        self.assertEqual(entry["difficulty"], "hard")

    def test_normal_duel_carries_difficulty(self):
        d = Duel("waiting")
        self.assertEqual((d.state()["difficulty"], d.state()["maxGuesses"]), ("normal", 8))
        entry = [x for x in P().get("/lobby")[1]["duels"] if x["id"] == d.id][0]
        self.assertEqual(entry["difficulty"], "normal")

    def test_hard_duel_secret_takes_five_pegs(self):
        d = Duel("setup", options={"difficulty": "hard"})
        self.assertEqual(d.host.post(d.path + "/secret", {"secret": A})[0], 400)
        self.assertEqual(d.host.post(d.path + "/secret", {"secret": HA})[0], 200)

    def test_normal_duel_rejects_new_colours(self):
        d = Duel("setup")
        self.assertEqual(d.host.post(d.path + "/secret", {"secret": ["pink", "red", "red", "red"]})[0], 400)
        self.assertEqual(d.host.post(d.path + "/secret", {"secret": HA})[0], 400)
        self.assertEqual(d.host.post(d.path + "/secret", {"secret": A})[0], 200)

    def test_hard_duel_can_be_won(self):
        d = Duel(options={"difficulty": "hard"}, secrets=(HA, HB))
        self.assertEqual(d.guess(d.first, MISS)[0], 400)
        status, body = d.guess(d.first, HMISS)
        self.assertEqual((status, body["guessesLeft"]), (200, 9))
        self.assertEqual((body["feedback"]["exact"], body["feedback"]["partial"]),
                         ref_score(d.second.secret, HMISS))
        d.guess(d.second, HMISS)
        d.win(d.host, miss=HMISS)
        state = d.state()
        self.assertEqual(state["winner"], d.host.id)
        self.assertEqual(state["secrets"], {d.host.id: HA, d.joiner.id: HB})

    def test_hard_duel_is_a_draw_after_ten_guesses_each(self):
        d = Duel(options={"difficulty": "hard"}, secrets=(HA, HB))
        for i in range(10):
            for who in (d.first, d.second):
                status, body = d.guess(who, HMISS)
                self.assertEqual(status, 200, f"round {i + 1}")
        state = d.state()
        self.assertEqual((state["status"], state["draw"], state["winner"]), ("finished", True, None))
