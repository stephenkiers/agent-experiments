import json
import unittest

from codeduel.duel_api import handle
from codeduel.duel_registry import DuelRegistry
from codeduel.players import PlayerRegistry

CODE = ["red", "blue", "green", "yellow"]


class DuelApiTest(unittest.TestCase):
    def setUp(self):
        self.players = PlayerRegistry()
        self.duels = DuelRegistry()
        self.host = self.player("Ann")
        self.joiner = self.player("Ben")
        self.outsider = self.player("Cat")

    def call(self, method, path, token=None, body=None):
        data = body if isinstance(body, bytes) else json.dumps(body).encode()
        header = None if token is None else f"Bearer {token}"
        return handle(self.players, self.duels, method, path, data, header)

    def player(self, name):
        status, payload = self.call("POST", "/players", body={"name": name})
        self.assertEqual(status, 201)
        self.assertEqual(set(payload), {"playerId", "token", "name"})
        return payload["token"]

    def open_duel(self):
        return f"/duels/{self.call('POST', '/duels', self.host)[1]['id']}"

    def assert_error(self, status, response):
        self.assertEqual(response[0], status)
        self.assertEqual(list(response[1]), ["error"])

    def test_other_routes_are_left_alone(self):
        for method, path in (
            ("GET", "/health"),
            ("POST", "/games"),
            ("GET", "/players"),
            ("GET", "/duels"),
            ("POST", "/lobby"),
            ("GET", "/lobby/"),
            ("POST", "/duels/x/secret/"),
        ):
            self.assertIsNone(self.call(method, path), path)

    def test_query_string_and_bearer_case(self):
        response = handle(
            self.players, self.duels, "GET", "/lobby?x=1", b"",
            f"bEARER {self.host}",
        )
        self.assertEqual(response, (200, {"duels": []}))

    def test_401(self):
        routes = (
            ("POST", "/duels"),
            ("GET", "/lobby"),
            ("GET", "/duels/nope"),
            ("POST", "/duels/nope/join"),
            ("POST", "/duels/nope/secret"),
            ("POST", "/duels/nope/guesses"),
        )
        headers = (None, "", "Bearer", "Bearer nope", self.host,
                   f"Basic {self.host}", f"Bearer {self.host} x")
        for method, path in routes:
            for header in headers:
                self.assert_error(401, handle(
                    self.players, self.duels, method, path, b"x", header))

    def test_bad_names(self):
        for body in (b"", b"[]", b"\xff", b"[" * 5000, {}, {"name": " "}):
            self.assert_error(400, self.call("POST", "/players", body=body))

    def test_error_order(self):
        for action in ("secret", "guesses"):
            self.assert_error(404, self.call(
                "POST", f"/duels/nope/{action}", self.host, b"x"))
        duel = self.open_duel()
        for action in ("secret", "guesses"):
            path = f"{duel}/{action}"
            self.assert_error(403, self.call("POST", path, self.outsider, b"x"))
            self.assert_error(409, self.call("POST", path, self.host, b"x"))
        self.assert_error(403, self.call("GET", duel, self.outsider))
        self.assert_error(409, self.call("POST", f"{duel}/join", self.host))
        self.call("POST", f"{duel}/join", self.joiner)
        self.assert_error(409, self.call("POST", f"{duel}/join", self.outsider))
        self.assert_error(400, self.call(
            "POST", f"{duel}/secret", self.host, b"x"))
        for token in (self.host, self.joiner):
            self.call("POST", f"{duel}/secret", token, {"secret": CODE})
        self.assert_error(409, self.call(
            "POST", f"{duel}/guesses", self.host, b"x"))
        self.assert_error(400, self.call(
            "POST", f"{duel}/guesses", self.joiner, b"x"))


if __name__ == "__main__":
    unittest.main()
