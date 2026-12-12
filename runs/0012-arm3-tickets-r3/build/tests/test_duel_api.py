import json
import threading
import unittest

from codeduel.api import Api
from codeduel.store import GameStore

HOST_CODE = ["red", "blue", "green", "yellow"]
JOINER_CODE = ["orange", "orange", "red", "blue"]
WRONG = ["purple"] * 4

STATE_KEYS = {"id", "status", "players", "turn", "winner", "draw",
              "maxGuesses"}
GUESS_KEYS = {"feedback", "status", "turn", "guessesLeft"}


def has_secret_key(value):
    if isinstance(value, dict):
        return (bool({"secret", "secrets"} & set(value))
                or any(map(has_secret_key, value.values())))
    return isinstance(value, list) and any(map(has_secret_key, value))


class DuelApiTestCase(unittest.TestCase):
    def setUp(self):
        self.api = Api(GameStore())
        self.host_id, self.host = self.new_player("Ana")
        self.joiner_id, self.joiner = self.new_player("Ben")
        self.stranger_id, self.stranger = self.new_player("Cat")

    def new_player(self, name):
        status, view = self.api.handle(
            "POST", "/players", json.dumps({"name": name}).encode())
        self.assertEqual(status, 201)
        return view["playerId"], "Bearer " + view["token"]

    def call(self, who, method, path, body=b""):
        if isinstance(body, dict):
            body = json.dumps(body).encode()
        status, view = self.api.handle(method, path, body, who)
        # Only a finished duel's state may carry secrets.
        if view.get("status") != "finished" or "players" not in view:
            self.assertFalse(has_secret_key(view), view)
        return status, view

    def state(self, who, duel):
        status, view = self.call(who, "GET", "/duels/" + duel)
        self.assertEqual(status, 200)
        return view

    def create(self):
        status, view = self.call(self.host, "POST", "/duels")
        self.assertEqual((status, view["status"]), (201, "waiting"))
        self.assertEqual(set(view), STATE_KEYS)
        return view["id"]

    def join(self, who, duel):
        return self.call(who, "POST", "/duels/%s/join" % duel)

    def secret(self, who, duel, code):
        return self.call(who, "POST", "/duels/%s/secret" % duel,
                         {"secret": code, "extra": 1})

    def guess(self, who, duel, code):
        return self.call(who, "POST", "/duels/%s/guesses" % duel,
                         {"guess": code, "extra": 1})

    def started(self):
        duel = self.create()
        self.assertEqual(self.join(self.joiner, duel)[0], 200)
        self.assertEqual(self.secret(self.host, duel, HOST_CODE)[0], 200)
        self.assertEqual(self.secret(self.joiner, duel, JOINER_CODE)[0], 200)
        return duel

    def play(self, who, duel, code):
        status, view = self.guess(who, duel, code)
        self.assertEqual(status, 200, view)
        self.assertEqual(set(view), GUESS_KEYS)
        return view


class PlayTest(DuelApiTestCase):
    def test_full_duel(self):
        duel = self.create()
        self.assertEqual(self.call(self.host, "GET", "/lobby"), (200, {
            "duels": [{"id": duel, "host": {"playerId": self.host_id,
                                            "name": "Ana"}}]}))
        status, view = self.join(self.joiner, duel)
        self.assertEqual((status, view["status"]), (200, "setup"))
        self.assertEqual(set(view), STATE_KEYS)
        self.assertEqual(self.call(self.stranger, "GET", "/lobby"),
                         (200, {"duels": []}))

        view = self.secret(self.host, duel, HOST_CODE)[1]
        self.assertEqual(set(view), STATE_KEYS)
        self.assertEqual([p["secretSet"] for p in view["players"]],
                         [True, False])
        view = self.secret(self.joiner, duel, JOINER_CODE)[1]
        self.assertEqual((view["status"], view["turn"]),
                         ("in_progress", self.joiner_id))

        self.assertEqual(self.play(self.joiner, duel, WRONG), {
            "feedback": {"exact": 0, "partial": 0}, "status": "in_progress",
            "turn": self.host_id, "guessesLeft": 7})
        # The host cracks the code second in the round, which ends the duel.
        self.assertEqual(self.play(self.host, duel, JOINER_CODE), {
            "feedback": {"exact": 4, "partial": 0}, "status": "finished",
            "turn": None, "guessesLeft": 7})

        view = self.state(self.joiner, duel)
        self.assertEqual(set(view), STATE_KEYS | {"secrets"})
        self.assertEqual(view["secrets"], {self.host_id: HOST_CODE,
                                           self.joiner_id: JOINER_CODE})
        self.assertEqual((view["winner"], view["draw"], view["turn"]),
                         (self.host_id, False, None))
        self.assertEqual(view["maxGuesses"], 8)
        self.assertEqual(view["players"][0], {
            "playerId": self.host_id, "name": "Ana", "secretSet": True,
            "guesses": [{"guess": JOINER_CODE,
                         "feedback": {"exact": 4, "partial": 0}}]})
        self.assertEqual(view["players"][1]["playerId"], self.joiner_id)

    def test_host_gets_one_more_guess_after_joiner_cracks(self):
        duel = self.started()
        result = self.play(self.joiner, duel, HOST_CODE)
        self.assertEqual((result["status"], result["turn"]),
                         ("in_progress", self.host_id))
        view = self.state(self.host, duel)
        self.assertNotIn("secrets", view)
        self.assertEqual(view["players"][1]["guesses"][0]["guess"], HOST_CODE)
        self.assertEqual(self.play(self.host, duel, WRONG)["status"],
                         "finished")
        self.assertEqual(self.state(self.host, duel)["winner"], self.joiner_id)

    def test_draw_when_guesses_run_out(self):
        duel = self.started()
        for _ in range(8):
            self.play(self.joiner, duel, WRONG)
            result = self.play(self.host, duel, WRONG)
        self.assertEqual((result["status"], result["guessesLeft"]),
                         ("finished", 0))
        view = self.state(self.host, duel)
        self.assertEqual((view["draw"], view["winner"]), (True, None))

    def test_duels_are_independent(self):
        first, second = self.started(), self.started()
        self.play(self.joiner, first, HOST_CODE)
        self.play(self.host, first, WRONG)
        view = self.state(self.host, second)
        self.assertEqual((view["status"], view["turn"]),
                         ("in_progress", self.joiner_id))
        self.assertEqual([p["guesses"] for p in view["players"]], [[], []])

    def test_lobby_is_oldest_first_and_includes_own(self):
        duels = [self.create() for _ in range(3)]
        view = self.call(self.host, "GET", "/lobby")[1]
        self.assertEqual([d["id"] for d in view["duels"]], duels)


class ErrorTest(DuelApiTestCase):
    def assertError(self, reply, status, message):
        self.assertEqual(reply, (status, {"error": message}))

    def test_unknown_token(self):
        duel = self.create()
        for method, path in (("POST", "/duels"), ("GET", "/lobby"),
                             ("GET", "/duels/" + duel),
                             ("GET", "/duels/nope"),
                             ("POST", "/duels/%s/join" % duel),
                             ("POST", "/duels/%s/secret" % duel),
                             ("POST", "/duels/%s/guesses" % duel)):
            for who in (None, "Bearer nope"):
                with self.subTest(path=path, who=who):
                    self.assertEqual(self.call(who, method, path)[0], 401)

    def test_unknown_duel(self):
        for reply in (self.call(self.host, "GET", "/duels/nope"),
                      self.join(self.host, "nope"),
                      self.secret(self.host, "nope", HOST_CODE),
                      self.guess(self.host, "nope", WRONG)):
            self.assertError(reply, 404, "We can't find that duel.")

    def test_stranger(self):
        duel = self.started()
        path = "/duels/" + duel
        for reply in (self.call(self.stranger, "GET", path),
                      self.call(self.stranger, "POST", path + "/secret", b"x"),
                      self.call(self.stranger, "POST", path + "/guesses",
                                b"x")):
            self.assertError(reply, 403, "You are not playing in this duel.")

    def test_join(self):
        duel = self.create()
        self.assertError(self.join(self.host, duel), 409,
                         "You can't join your own duel.")
        self.join(self.joiner, duel)
        for who in (self.stranger, self.joiner):
            self.assertError(self.join(who, duel), 409,
                             "This duel can't be joined any more.")

    def test_secret_state(self):
        duel = self.create()
        self.assertError(self.secret(self.host, duel, HOST_CODE), 409,
                         "Wait for another player to join first.")
        self.join(self.joiner, duel)
        self.secret(self.host, duel, HOST_CODE)
        locked = "Your secret code is already locked in."
        self.assertError(self.secret(self.host, duel, WRONG), 409, locked)
        self.secret(self.joiner, duel, JOINER_CODE)
        self.assertError(self.secret(self.host, duel, WRONG), 409, locked)
        self.play(self.joiner, duel, WRONG)
        self.play(self.host, duel, JOINER_CODE)
        self.assertError(self.secret(self.host, duel, WRONG), 409, locked)

    def test_guess_state(self):
        duel = self.create()
        not_started = "The duel hasn't started yet."
        self.assertError(self.guess(self.host, duel, WRONG), 409, not_started)
        self.join(self.joiner, duel)
        self.assertError(self.guess(self.joiner, duel, WRONG), 409,
                         not_started)
        self.secret(self.host, duel, HOST_CODE)
        self.secret(self.joiner, duel, JOINER_CODE)
        self.assertError(
            self.call(self.host, "POST", "/duels/%s/guesses" % duel, b"x"),
            409, "It's not your turn yet.")
        self.play(self.joiner, duel, HOST_CODE)
        self.play(self.host, duel, WRONG)
        self.assertError(self.guess(self.joiner, duel, WRONG), 409,
                         "This duel is over.")

    def test_bad_bodies_change_nothing(self):
        duel = self.create()
        self.join(self.joiner, duel)
        colours = ("Use only these colours: red, blue, green, yellow, "
                   "orange, purple.")
        count = "Pick exactly 4 colours."

        def check(who, action, key, unreadable):
            path = "/duels/%s/%s" % (duel, action)
            before = self.state(who, duel)
            for body, message in (
                    (b"", unreadable), (b"x", unreadable),
                    (b"[]", unreadable), (b"{}", count),
                    ({key: ["red"]}, count), ({key: ["pink"] * 4}, colours)):
                with self.subTest(action=action, body=body):
                    self.assertError(self.call(who, "POST", path, body),
                                     400, message)
            self.assertEqual(self.state(who, duel), before)

        check(self.host, "secret", "secret",
              "We couldn't read your secret code. Please try again.")
        self.secret(self.host, duel, HOST_CODE)
        self.secret(self.joiner, duel, JOINER_CODE)
        check(self.joiner, "guesses", "guess",
              "We couldn't read your guess. Please try again.")


class ConcurrencyTest(DuelApiTestCase):
    def race(self, actions):
        barrier = threading.Barrier(len(actions))
        statuses = []

        def run(action):
            barrier.wait()
            statuses.append(action()[0])

        threads = [threading.Thread(target=run, args=(a,)) for a in actions]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join()
        return sorted(statuses)

    def test_only_one_join_succeeds(self):
        duel = self.create()
        players = [self.new_player("P%d" % i)[1] for i in range(20)]
        statuses = self.race(
            [lambda who=who: self.join(who, duel) for who in players])
        self.assertEqual(statuses, [200] + [409] * 19)

    def test_only_one_guess_per_turn(self):
        duel = self.started()
        statuses = self.race(
            [lambda: self.guess(self.joiner, duel, WRONG)] * 20)
        self.assertEqual(statuses, [200] + [409] * 19)


if __name__ == "__main__":
    unittest.main()
