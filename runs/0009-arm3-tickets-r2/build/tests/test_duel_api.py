import json
import unittest

from codeduel.api import handle
from codeduel.app import App

HOST_SECRET = ["red", "blue", "green", "yellow"]
JOINER_SECRET = ["purple", "purple", "orange", "orange"]
MISS = ["red", "red", "red", "red"]  # scores 1 exact on the host's secret, 0 on the joiner's


class DuelApiTest(unittest.TestCase):
    def setUp(self):
        self.app = App()
        self.host_id, self.host = self.register("Ana")
        self.joiner_id, self.joiner = self.register("Ben")

    def register(self, name):
        status, player = handle(
            self.app, "POST", "/players", json.dumps({"name": name}).encode())
        self.assertEqual(status, 201)
        return player["playerId"], f"Bearer {player['token']}"

    def call(self, method, path, token, payload=None):
        body = b"" if payload is None else json.dumps(payload).encode()
        return handle(self.app, method, path, body, token)

    def open(self):
        status, state = self.call("POST", "/duels", self.host)
        self.assertEqual(status, 201)
        return f"/duels/{state['id']}"

    def join(self, path):
        self.assertEqual(self.call("POST", path + "/join", self.joiner)[0], 200)

    def set_secret(self, path, token, code):
        return self.call("POST", path + "/secret", token, {"secret": code})

    def guess(self, path, token, colours):
        return self.call("POST", path + "/guesses", token, {"guess": colours})

    def start(self):
        path = self.open()
        self.join(path)
        self.assertEqual(self.set_secret(path, self.host, HOST_SECRET)[0], 200)
        self.assertEqual(self.set_secret(path, self.joiner, JOINER_SECRET)[0], 200)
        return path

    def state(self, path):
        status, state = self.call("GET", path, self.host)
        self.assertEqual(status, 200)
        return state

    def assert_error(self, response, status):
        self.assertEqual(response[0], status, response)
        self.assertEqual(list(response[1]), ["error"])

    def test_whole_duel(self):
        status, state = self.call("POST", "/duels", self.host)
        duel_id = state["id"]
        path = f"/duels/{duel_id}"
        host = {"playerId": self.host_id, "name": "Ana",
                "secretSet": False, "guesses": []}
        joiner = {"playerId": self.joiner_id, "name": "Ben",
                  "secretSet": False, "guesses": []}
        expected = {"id": duel_id, "status": "waiting", "players": [host],
                    "turn": None, "winner": None, "draw": False, "maxGuesses": 8}
        self.assertEqual((status, state), (201, expected))
        entry = {"id": duel_id, "host": {"playerId": self.host_id, "name": "Ana"}}
        for token in (self.host, self.joiner):
            self.assertEqual(self.call("GET", "/lobby?x=1", token),
                             (200, {"duels": [entry]}))

        expected.update(status="setup", players=[host, joiner])
        self.assertEqual(self.call("POST", path + "/join", self.joiner),
                         (200, expected))
        self.assertEqual(self.call("GET", "/lobby", self.host), (200, {"duels": []}))

        host["secretSet"] = True
        self.assertEqual(self.set_secret(path, self.host, HOST_SECRET),
                         (200, expected))
        joiner["secretSet"] = True
        expected.update(status="in_progress", turn=self.joiner_id)
        self.assertEqual(self.set_secret(path, self.joiner, JOINER_SECRET),
                         (200, expected))

        self.assertEqual(self.guess(path, self.joiner, MISS), (200, {
            "feedback": {"exact": 1, "partial": 0}, "status": "in_progress",
            "turn": self.host_id, "guessesLeft": 7}))
        joiner["guesses"] = [{"guess": MISS, "feedback": {"exact": 1, "partial": 0}}]
        expected["turn"] = self.host_id
        self.assertEqual(self.call("GET", path, self.joiner), (200, expected))

        self.assertEqual(self.guess(path, self.host, JOINER_SECRET), (200, {
            "feedback": {"exact": 4, "partial": 0}, "status": "finished",
            "turn": None, "guessesLeft": 7}))
        host["guesses"] = [
            {"guess": JOINER_SECRET, "feedback": {"exact": 4, "partial": 0}}]
        expected.update(status="finished", turn=None, winner=self.host_id, secrets={
            self.host_id: HOST_SECRET, self.joiner_id: JOINER_SECRET})
        self.assertEqual(self.state(path), expected)
        self.assert_error(self.guess(path, self.joiner, MISS), 409)
        self.assert_error(self.set_secret(path, self.host, HOST_SECRET), 409)

    def test_draw(self):
        path = self.start()
        miss = ["yellow"] * 4
        for _ in range(8):
            for token in (self.joiner, self.host):
                self.assertNotIn("secrets", self.state(path))
                status, result = self.guess(path, token, miss)
                self.assertEqual(status, 200)
                self.assertNotIn("secrets", result)
        state = self.state(path)
        self.assertEqual(
            (state["status"], state["winner"], state["draw"], state["turn"]),
            ("finished", None, True, None))
        self.assertEqual(state["secrets"], {
            self.host_id: HOST_SECRET, self.joiner_id: JOINER_SECRET})

    def test_unauthorised(self):
        path = self.open()
        for token in (None, "Bearer nope", self.host.split()[1]):
            for target in (path, "/duels/nope"):
                for method, url in (
                        ("GET", target), ("POST", target + "/join"),
                        ("POST", target + "/secret"), ("POST", target + "/guesses"),
                        ("POST", "/duels"), ("GET", "/lobby")):
                    with self.subTest(token=token, method=method, url=url):
                        self.assert_error(self.call(method, url, token), 401)

    def test_not_found(self):
        path = self.open()
        for method, url in (
                ("GET", "/duels/nope"), ("POST", "/duels/nope/join"),
                ("POST", "/duels/nope/secret"), ("POST", "/duels/nope/guesses")):
            with self.subTest(method=method, url=url):
                self.assertEqual(self.call(method, url, self.host),
                                 (404, {"error": "duel not found"}))
        for method, url in (
                ("GET", "/duels"), ("GET", "/duels/"), ("POST", "/lobby"),
                ("GET", path + "/"), ("GET", path + "/join"), ("POST", path),
                ("POST", path + "/secret/x")):
            for token in (None, self.host):
                with self.subTest(method=method, url=url, token=token):
                    self.assertEqual(self.call(method, url, token),
                                     (404, {"error": "not found"}))

    def test_conflicts_and_forbidden(self):
        _, third = self.register("Cat")
        path = self.open()
        self.assert_error(self.call("POST", path + "/join", self.host), 409)
        self.assert_error(self.set_secret(path, self.host, HOST_SECRET), 409)
        self.join(path)
        self.assert_error(self.call("POST", path + "/join", third), 409)
        self.assert_error(self.call("GET", path, third), 403)
        # 403 comes before the body is looked at.
        self.assert_error(self.call("POST", path + "/secret", third), 403)
        self.assert_error(self.call("POST", path + "/guesses", third), 403)
        self.assert_error(self.guess(path, self.joiner, MISS), 409)
        self.assertEqual(self.set_secret(path, self.host, HOST_SECRET)[0], 200)
        self.assert_error(self.set_secret(path, self.host, JOINER_SECRET), 409)
        self.assertEqual(self.set_secret(path, self.joiner, JOINER_SECRET)[0], 200)
        self.assert_error(self.guess(path, self.host, MISS), 409)

    def test_bad_codes_change_nothing(self):
        path = self.open()
        self.join(path)
        before = self.state(path)
        for payload in (None, [], {}, {"secret": "red"}, {"secret": ["red"]},
                        {"secret": ["red", "red", "red", "pink"]}):
            with self.subTest(payload=payload):
                self.assert_error(
                    self.call("POST", path + "/secret", self.host, payload), 400)
        self.assertEqual(self.state(path), before)
        self.assertEqual(self.set_secret(path, self.host, "red")[1],
                         {"error": "secret must be a list of 4 colours"})

        self.set_secret(path, self.host, HOST_SECRET)
        self.set_secret(path, self.joiner, JOINER_SECRET)
        before = self.state(path)
        for payload in (None, {}, {"guess": ["red"]}, {"guess": [1, 2, 3, 4]}):
            with self.subTest(payload=payload):
                self.assert_error(
                    self.call("POST", path + "/guesses", self.joiner, payload), 400)
        self.assertEqual(self.state(path), before)

    def test_duels_are_independent(self):
        first = self.start()
        second = self.start()
        before = self.state(second)
        self.guess(first, self.joiner, HOST_SECRET)
        self.guess(first, self.host, MISS)
        self.assertEqual(self.state(first)["winner"], self.joiner_id)
        self.assertEqual(self.state(second), before)


if __name__ == "__main__":
    unittest.main()
