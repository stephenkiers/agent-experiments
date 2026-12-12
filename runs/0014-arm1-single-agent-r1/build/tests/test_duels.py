"""Checks the duel part of the contract over real HTTP."""

from concurrent.futures import ThreadPoolExecutor

from . import test_http

HOST_SECRET = ["red", "red", "blue", "green"]
JOINER_SECRET = ["yellow", "orange", "purple", "purple"]
MISS = ["green"] * 4  # cracks neither secret


class DuelTest(test_http.ServerTestCase):
    def player(self, name):
        status, player = self.call("POST", "/players", {"name": name})
        self.assertEqual(status, 201)
        return player

    def setUp(self):
        super().setUp()
        self.host, self.joiner = self.player("Ada"), self.player("Bo")
        status, duel = self.as_(self.host, "POST", "/duels")
        self.assertEqual((status, duel["status"]), (201, "waiting"))
        self.duel = "/duels/" + duel["id"]

    def as_(self, player, method, path, body=None):
        return self.call(method, path, body, player["token"])

    def secret(self, player, code):
        return self.as_(player, "POST", self.duel + "/secret", {"secret": code})

    def guess(self, player, code):
        return self.as_(player, "POST", self.duel + "/guesses", {"guess": code})

    def state(self, player):
        return self.as_(player, "GET", self.duel)[1]

    def start(self):
        self.as_(self.joiner, "POST", self.duel + "/join")
        self.secret(self.host, HOST_SECRET)
        self.secret(self.joiner, JOINER_SECRET)

    def lobby(self):
        return self.as_(self.joiner, "GET", "/lobby")[1]["duels"]

    def test_names(self):
        for body in ({}, {"name": ""}, {"name": "   "}, {"name": 7}, {"name": "x" * 21}):
            self.assertEqual(self.call("POST", "/players", body)[0], 400, body)
        self.assertEqual(self.player("  Ada  ")["name"], "Ada")
        self.assertEqual(len(self.player("x" * 20)["name"]), 20)

    def test_token_is_needed(self):
        for method, path in (("POST", "/duels"), ("GET", "/lobby"), ("GET", self.duel),
                             ("POST", self.duel + "/join"), ("POST", self.duel + "/secret"),
                             ("POST", self.duel + "/guesses"), ("GET", "/duels/nope")):
            for token in (None, "wrong", self.host["playerId"]):
                self.assertEqual(self.call(method, path, token=token)[0], 401, path)

    def test_lobby_join_and_strangers(self):
        self.assertEqual(self.lobby(), [{"id": self.duel.split("/")[-1], "host": {
            "playerId": self.host["playerId"], "name": "Ada"},
            "difficulty": "normal"}])
        self.assertEqual(self.as_(self.host, "POST", self.duel + "/join")[0], 409)
        self.assertEqual(self.secret(self.host, HOST_SECRET)[0], 409)
        status, duel = self.as_(self.joiner, "POST", self.duel + "/join")
        self.assertEqual((status, duel["status"]), (200, "setup"))
        self.assertEqual([p["name"] for p in duel["players"]], ["Ada", "Bo"])
        self.assertEqual(self.lobby(), [])
        other = self.player("Cy")
        self.assertEqual(self.as_(other, "POST", self.duel + "/join")[0], 409)
        self.assertEqual(self.as_(other, "GET", self.duel)[0], 403)
        self.assertEqual(self.secret(other, HOST_SECRET)[0], 403)
        self.assertEqual(self.guess(other, MISS)[0], 403)
        self.assertEqual(self.as_(other, "GET", "/duels/nope")[0], 404)

    def test_setup_locks_secrets_and_hides_them(self):
        self.as_(self.joiner, "POST", self.duel + "/join")
        self.assertEqual(self.guess(self.joiner, MISS)[0], 409)
        self.assertEqual(self.secret(self.host, ["red"])[0], 400)
        status, duel = self.secret(self.host, HOST_SECRET)
        self.assertEqual((status, duel["status"]), (200, "setup"))
        self.assertEqual([p["secretSet"] for p in duel["players"]], [True, False])
        self.assertEqual(self.secret(self.host, MISS)[0], 409)
        duel = self.secret(self.joiner, JOINER_SECRET)[1]
        self.assertEqual((duel["status"], duel["turn"]), ("in_progress", self.joiner["playerId"]))
        self.assertNotIn("secrets", duel)
        self.assertNotIn("purple", str(self.state(self.host)))

    def test_turns_and_invalid_guess(self):
        self.start()
        self.assertEqual(self.guess(self.host, MISS)[0], 409)
        self.assertEqual(self.guess(self.joiner, ["pink"] * 4)[0], 400)
        self.assertEqual(self.guess(self.joiner, MISS)[1], {
            "feedback": {"exact": 1, "partial": 0}, "status": "in_progress",
            "turn": self.host["playerId"], "guessesLeft": 7})
        self.assertEqual(self.guess(self.joiner, MISS)[0], 409)
        self.assertEqual(self.state(self.host)["players"][1]["guesses"],
                         [{"guess": MISS, "feedback": {"exact": 1, "partial": 0}}])

    def check_end(self, winner, draw):
        for player in (self.host, self.joiner):
            duel = self.state(player)
            self.assertEqual((duel["status"], duel["turn"], duel["winner"], duel["draw"]),
                             ("finished", None, winner and winner["playerId"], draw))
            self.assertEqual(duel["secrets"], {self.host["playerId"]: HOST_SECRET,
                                               self.joiner["playerId"]: JOINER_SECRET})
        self.assertEqual(self.guess(self.joiner, MISS)[0], 409)
        self.assertEqual(self.secret(self.host, MISS)[0], 409)

    def test_first_guesser_wins_after_reply(self):
        self.start()
        self.assertEqual(self.guess(self.joiner, HOST_SECRET)[1]["status"], "in_progress")
        self.assertNotIn("secrets", self.state(self.host))
        self.assertEqual(self.guess(self.host, MISS)[1]["status"], "finished")
        self.check_end(self.joiner, False)

    def test_both_crack_is_a_draw(self):
        self.start()
        self.guess(self.joiner, HOST_SECRET)
        self.guess(self.host, JOINER_SECRET)
        self.check_end(None, True)

    def test_second_guesser_wins_at_once(self):
        self.start()
        self.guess(self.joiner, MISS)
        self.guess(self.host, JOINER_SECRET)
        self.check_end(self.host, False)

    def test_nobody_cracks_in_eight_is_a_draw(self):
        self.start()
        for _ in range(8):
            self.assertEqual(self.guess(self.joiner, MISS)[0], 200)
            last = self.guess(self.host, MISS)[1]
        self.assertEqual((last["status"], last["guessesLeft"]), ("finished", 0))
        self.check_end(None, True)

    def test_only_one_of_many_can_join(self):
        others = [self.player(f"p{n}") for n in range(8)]
        with ThreadPoolExecutor(8) as pool:
            statuses = list(pool.map(
                lambda p: self.as_(p, "POST", self.duel + "/join")[0], others))
        self.assertEqual(sorted(statuses), [200] + [409] * 7)

    def forfeit(self, player):
        return self.as_(player, "POST", self.duel + "/forfeit")

    def join(self):
        self.as_(self.joiner, "POST", self.duel + "/join")

    def check_forfeited(self, loser, winner, secrets):
        status, duel = self.forfeit(loser)
        self.assertEqual(status, 200)
        self.assertEqual(
            (duel["status"], duel["winner"], duel["draw"], duel["turn"],
             duel["forfeitedBy"], duel["secrets"]),
            ("finished", winner["playerId"], False, None, loser["playerId"], secrets))
        self.assertEqual(self.state(winner), duel)
        for player in (loser, winner):
            self.assertEqual(self.forfeit(player)[0], 409)
            self.assertEqual(self.guess(player, MISS)[0], 409)
            self.assertEqual(self.secret(player, MISS),
                             (409, {"error": "This duel is over."}))

    def test_forfeit_refusals(self):
        self.assertEqual(self.forfeit(self.host)[0], 409)  # still waiting
        self.assertIsNone(self.state(self.host)["forfeitedBy"])
        self.assertEqual(self.forfeit(self.player("Cy"))[0], 403)
        self.assertEqual(self.as_(self.host, "POST", "/duels/nope/forfeit")[0], 404)
        self.assertEqual(self.call("POST", self.duel + "/forfeit")[0], 401)

    def test_forfeit_in_setup_with_no_secrets(self):
        self.join()
        self.check_forfeited(self.host, self.joiner, {})

    def test_forfeit_in_setup_with_one_secret(self):
        self.join()
        self.secret(self.host, HOST_SECRET)
        self.check_forfeited(
            self.joiner, self.host, {self.host["playerId"]: HOST_SECRET})

    def test_forfeit_in_progress_out_of_turn(self):
        self.start()  # the joiner's turn
        self.check_forfeited(self.host, self.joiner, {
            self.host["playerId"]: HOST_SECRET,
            self.joiner["playerId"]: JOINER_SECRET})

    def rematch(self, player, path=None):
        return self.as_(player, "POST", (path or self.duel) + "/rematch")

    def test_rematch_refusals(self):
        self.assertEqual(self.rematch(self.host)[0], 409)  # waiting
        self.join()
        self.assertEqual(self.rematch(self.host)[0], 409)  # setup
        self.start()
        self.assertEqual(self.rematch(self.joiner)[0], 409)  # in progress
        self.forfeit(self.host)
        self.assertEqual(self.rematch(self.player("Cy"))[0], 403)
        self.assertEqual(self.rematch(self.host, "/duels/nope")[0], 404)
        self.assertEqual(self.call("POST", self.duel + "/rematch")[0], 401)
        self.assertIsNone(self.state(self.host)["rematchId"])

    def test_rematch_swaps_roles_and_is_made_once(self):
        self.join()
        self.forfeit(self.host)
        status, new = self.rematch(self.host)
        self.assertEqual((status, new["status"], new["difficulty"], new["rematchId"]),
                         (201, "setup", "normal", None))
        self.assertEqual([p["name"] for p in new["players"]], ["Bo", "Ada"])
        self.assertEqual(self.state(self.joiner)["rematchId"], new["id"])
        for player in (self.host, self.joiner):
            self.assertEqual(self.rematch(player), (200, new))
        self.assertEqual(self.lobby(), [])
        self.duel = "/duels/" + new["id"]
        self.secret(self.host, HOST_SECRET)
        duel = self.secret(self.joiner, JOINER_SECRET)[1]
        self.assertEqual(duel["turn"], self.host["playerId"])
        self.forfeit(self.joiner)
        status, third = self.rematch(self.joiner)
        self.assertEqual(status, 201)
        self.assertEqual([p["name"] for p in third["players"]], ["Ada", "Bo"])

    def test_only_one_rematch_when_many_ask(self):
        self.join()
        self.forfeit(self.host)
        with ThreadPoolExecutor(8) as pool:
            results = list(pool.map(self.rematch, [self.host, self.joiner] * 4))
        self.assertEqual(sorted(status for status, _ in results), [200] * 7 + [201])
        self.assertEqual(len({duel["id"] for _, duel in results}), 1)
