import json
import threading
import unittest

from codeduel import duel_api
from codeduel.duel_store import DuelStore
from codeduel.players import PlayerStore

HOST_SECRET = ["red", "red", "blue", "blue"]
JOINER_SECRET = ["green", "green", "yellow", "yellow"]
WRONG = ["orange", "orange", "orange", "orange"]
MISS = {"guess": WRONG, "feedback": {"exact": 0, "partial": 0}}


def encode(field, value):
    return json.dumps({field: value}).encode()


class ApiTestCase(unittest.TestCase):
    def setUp(self):
        self.players = PlayerStore()
        self.duels = DuelStore()
        self.ann = self.register("Ann")
        self.ben = self.register("Ben")

    def call(self, method, path, who=None, body=b""):
        auth = f"Bearer {who['token']}" if who else None
        return duel_api.handle(
            self.players, self.duels, method, path, body, auth)

    def register(self, name):
        status, player = self.call("POST", "/players",
                                   body=encode("name", name))
        self.assertEqual(status, 201)
        return player

    def create(self):
        status, state = self.call("POST", "/duels", self.ann)
        self.assertEqual(status, 201)
        return f"/duels/{state['id']}"

    def set_secret(self, duel, who, secret):
        return self.call("POST", duel + "/secret", who,
                         encode("secret", secret))

    def guess(self, duel, who, guess):
        return self.call("POST", duel + "/guesses", who,
                         encode("guess", guess))

    def start(self):
        """Ann hosts, Ben joins, both set secrets."""
        duel = self.create()
        self.call("POST", duel + "/join", self.ben)
        self.set_secret(duel, self.ann, HOST_SECRET)
        self.set_secret(duel, self.ben, JOINER_SECRET)
        return duel

    def entry(self, who, secret_set, guesses=()):
        return {"playerId": who["playerId"], "name": who["name"],
                "secretSet": secret_set, "guesses": list(guesses)}

    def state(self, duel, status, players, turn=None, winner=None,
              draw=False):
        return {"id": duel.rsplit("/", 1)[1], "status": status,
                "players": players, "turn": turn, "winner": winner,
                "draw": draw, "maxGuesses": 8}


class FlowTest(ApiTestCase):
    def test_register_shape_and_trimmed_name(self):
        status, player = self.call("POST", "/players",
                                   body=encode("name", "  Cat "))
        self.assertEqual(status, 201)
        self.assertEqual(set(player), {"playerId", "token", "name"})
        self.assertEqual(player["name"], "Cat")

    def test_full_duel(self):
        ann, ben = self.ann["playerId"], self.ben["playerId"]
        status, created = self.call("POST", "/duels", self.ann, b"junk")
        duel = f"/duels/{created['id']}"
        self.assertEqual((status, created), (201, self.state(
            duel, "waiting", [self.entry(self.ann, False)])))
        self.assertEqual(self.call("GET", "/lobby", self.ben), (200, {"duels": [
            {"id": created["id"], "host": {"playerId": ann, "name": "Ann"}}]}))

        self.assertEqual(
            self.call("POST", duel + "/join", self.ben, b"junk"),
            (200, self.state(duel, "setup", [
                self.entry(self.ann, False), self.entry(self.ben, False)])))
        self.assertEqual(
            self.set_secret(duel, self.ann, HOST_SECRET),
            (200, self.state(duel, "setup", [
                self.entry(self.ann, True), self.entry(self.ben, False)])))
        self.assertEqual(
            self.set_secret(duel, self.ben, JOINER_SECRET),
            (200, self.state(duel, "in_progress", [
                self.entry(self.ann, True), self.entry(self.ben, True)],
                turn=ben)))

        self.assertEqual(self.guess(duel, self.ben, WRONG), (200, {
            "feedback": {"exact": 0, "partial": 0}, "status": "in_progress",
            "turn": ann, "guessesLeft": 7}))
        self.assertEqual(
            self.call("GET", duel + "?x=1", self.ben),
            (200, self.state(duel, "in_progress", [
                self.entry(self.ann, True),
                self.entry(self.ben, True, [MISS])], turn=ann)))
        self.assertEqual(self.guess(duel, self.ann, JOINER_SECRET), (200, {
            "feedback": {"exact": 4, "partial": 0}, "status": "finished",
            "turn": None, "guessesLeft": 7}))

        won = {"guess": JOINER_SECRET, "feedback": {"exact": 4, "partial": 0}}
        expected = self.state(duel, "finished", [
            self.entry(self.ann, True, [won]),
            self.entry(self.ben, True, [MISS])], winner=ann)
        expected["secrets"] = {ann: HOST_SECRET, ben: JOINER_SECRET}
        self.assertEqual(self.call("GET", duel, self.ben), (200, expected))

    def last_reply(self, host_guess):
        duel = self.start()
        ann, ben = self.ann["playerId"], self.ben["playerId"]
        status, result = self.guess(duel, self.ben, HOST_SECRET)
        self.assertEqual(result, {
            "feedback": {"exact": 4, "partial": 0}, "status": "in_progress",
            "turn": ann, "guessesLeft": 7})
        _, state = self.call("GET", duel, self.ann)
        self.assertEqual(
            (state["status"], state["turn"], state["winner"], state["draw"]),
            ("in_progress", ann, None, False))
        self.assertNotIn("secrets", state)

        _, result = self.guess(duel, self.ann, host_guess)
        self.assertEqual((result["status"], result["turn"]), ("finished", None))
        _, state = self.call("GET", duel, self.ann)
        self.assertEqual(state["secrets"],
                         {ann: HOST_SECRET, ben: JOINER_SECRET})
        return state

    def test_joiner_wins_after_the_last_reply(self):
        state = self.last_reply(WRONG)
        self.assertEqual((state["winner"], state["draw"]),
                         (self.ben["playerId"], False))

    def test_last_reply_can_draw(self):
        state = self.last_reply(JOINER_SECRET)
        self.assertEqual((state["winner"], state["draw"]), (None, True))

    def test_secrets_stay_hidden_until_finished(self):
        duel = self.create()
        responses = [
            self.call("GET", duel, self.ann),
            self.call("GET", "/lobby", self.ann),
            self.call("POST", duel + "/join", self.ben),
            self.set_secret(duel, self.ann, HOST_SECRET),
            self.set_secret(duel, self.ben, JOINER_SECRET),
        ]
        for _ in range(8):
            responses.append(self.guess(duel, self.ben, WRONG))
            responses.append(self.call("GET", duel, self.ann))
            responses.append(self.guess(duel, self.ann, WRONG))
        final = responses.pop()[1]
        self.assertEqual(final["status"], "finished")
        for _, payload in responses:
            text = json.dumps(payload)
            for hidden in ('"secrets"', '"token"', json.dumps(HOST_SECRET),
                           json.dumps(JOINER_SECRET)):
                self.assertNotIn(hidden, text)
        _, state = self.call("GET", duel, self.ann)
        self.assertTrue(state["draw"])
        self.assertIn("secrets", state)


class ErrorTest(ApiTestCase):
    def assert_error(self, response, status, message=None):
        self.assertEqual(response[0], status, response)
        self.assertEqual(set(response[1]), {"error"})
        if message:
            self.assertEqual(response[1]["error"], message)

    def test_401_on_every_protected_route(self):
        duel = self.create()
        routes = [("POST", "/duels"), ("GET", "/lobby"), ("GET", duel),
                  ("POST", duel + "/join"), ("POST", duel + "/secret"),
                  ("POST", duel + "/guesses"), ("GET", "/duels/nope")]
        token = self.ann["token"]
        headers = [None, "", "Bearer", token, f"Basic {token}",
                   "Bearer nope", f"Bearer {token} extra"]
        for method, path in routes:
            for header in headers:
                self.assert_error(
                    duel_api.handle(self.players, self.duels, method, path,
                                    b"", header),
                    401, "Please pick a name to play.")

    def test_bearer_in_any_case(self):
        status, _ = duel_api.handle(
            self.players, self.duels, "GET", "/lobby", b"",
            f"bEARER {self.ann['token']}")
        self.assertEqual(status, 200)

    def test_403_and_it_comes_before_state_and_body(self):
        duel = self.create()
        cat = self.register("Cat")
        for response in (self.call("GET", duel, cat),
                         self.set_secret(duel, cat, "bad"),
                         self.guess(duel, cat, "bad")):
            self.assert_error(response, 403,
                              "You're not playing in this duel.")

    def test_404(self):
        for method, suffix in (("GET", ""), ("POST", "/join"),
                               ("POST", "/secret"), ("POST", "/guesses")):
            self.assert_error(
                self.call(method, "/duels/nope" + suffix, self.ann),
                404, "We can't find that duel.")

    def test_each_409_comes_before_the_body(self):
        duel = self.create()
        self.assert_error(self.call("POST", duel + "/join", self.ann), 409)
        self.assert_error(self.set_secret(duel, self.ann, "bad"), 409)
        self.assert_error(self.guess(duel, self.ann, "bad"), 409)
        self.call("POST", duel + "/join", self.ben)
        cat = self.register("Cat")
        self.assert_error(self.call("POST", duel + "/join", cat), 409)
        self.assert_error(self.guess(duel, self.ben, WRONG), 409)
        self.set_secret(duel, self.ann, HOST_SECRET)
        self.assert_error(self.set_secret(duel, self.ann, "bad"), 409)
        self.set_secret(duel, self.ben, JOINER_SECRET)
        self.assert_error(self.guess(duel, self.ann, "bad"), 409,
                          "It's not your turn yet.")
        self.guess(duel, self.ben, WRONG)
        self.guess(duel, self.ann, JOINER_SECRET)
        self.assert_error(self.guess(duel, self.ben, WRONG), 409,
                          "This duel is over.")

    def test_400_for_name_secret_and_guess(self):
        for body in (b"", b"[]", b"{", b"[" * 100_000, encode("name", "  "),
                     encode("name", "x" * 21)):
            self.assert_error(self.call("POST", "/players", body=body), 400)
        duel = self.create()
        self.call("POST", duel + "/join", self.ben)
        self.assert_error(self.set_secret(duel, self.ann, ["red"]), 400)
        self.set_secret(duel, self.ann, HOST_SECRET)
        self.set_secret(duel, self.ben, JOINER_SECRET)
        self.assert_error(self.guess(duel, self.ben, ["pink"] * 4), 400)
        _, state = self.call("GET", duel, self.ben)
        self.assertEqual(state["turn"], self.ben["playerId"])

    def test_lobby_lists_only_waiting_duels(self):
        first, second = self.create(), self.create()
        self.call("POST", first + "/join", self.ben)
        _, lobby = self.call("GET", "/lobby", self.ann)
        self.assertEqual([f"/duels/{d['id']}" for d in lobby["duels"]],
                         [second])

    def test_only_one_of_many_joiners_gets_in(self):
        duel = self.create()
        joiners = [self.register(f"P{i}") for i in range(30)]
        barrier = threading.Barrier(len(joiners))
        statuses = []

        def join(who):
            barrier.wait()
            statuses.append(self.call("POST", duel + "/join", who)[0])

        threads = [threading.Thread(target=join, args=(who,))
                   for who in joiners]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join()
        self.assertEqual(sorted(statuses), [200] + [409] * 29)

    def test_other_paths_and_methods_are_not_handled(self):
        for method, path in (
            ("GET", "/health"), ("POST", "/games"), ("GET", "/games/x"),
            ("GET", "/players"), ("GET", "/duels"), ("POST", "/lobby"),
            ("POST", "/duels/x"), ("GET", "/duels/x/join"),
            ("DELETE", "/duels/x"), ("GET", "/duels/x/secret"),
            ("GET", "/duels/x/guesses"), ("GET", "/duels/"),
            ("POST", "/duels/x/join/"), ("GET", "/"),
        ):
            self.assertIsNone(self.call(method, path), (method, path))


if __name__ == "__main__":
    unittest.main()
