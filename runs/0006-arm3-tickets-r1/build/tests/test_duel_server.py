import http.client
import json
import threading
import unittest
from unittest import mock

from codeduel.registry import GameRegistry
from codeduel.server import make_server

HOST_CODE = ["orange", "orange", "purple", "purple"]
JOINER_CODE = ["red", "blue", "green", "yellow"]
MISS = ["red"] * 4
STATE_KEYS = {"id", "status", "players", "turn", "winner", "draw", "maxGuesses"}
GUESS_KEYS = {"feedback", "status", "turn", "guessesLeft"}


class DuelServerTest(unittest.TestCase):
    def setUp(self):
        self.server = make_server(0, GameRegistry(), host="127.0.0.1")
        thread = threading.Thread(target=self.server.serve_forever)
        thread.start()
        self.addCleanup(thread.join)
        self.addCleanup(self.server.server_close)
        self.addCleanup(self.server.shutdown)
        # Keep the request log out of the test output.
        patcher = mock.patch("codeduel.server.Handler.log_message")
        patcher.start()
        self.addCleanup(patcher.stop)
        self.seen = []  # every response body

    def request(self, method, path, player=None, body=None, status=200):
        connection = http.client.HTTPConnection(
            "127.0.0.1", self.server.server_port, timeout=5
        )
        self.addCleanup(connection.close)
        headers = {}
        if player:
            headers["Authorization"] = f"Bearer {player['token']}"
        data = None if body is None else json.dumps(body)
        connection.request(method, path, body=data, headers=headers)
        response = connection.getresponse()
        payload = json.loads(response.read())
        self.assertEqual(response.status, status, payload)
        self.seen.append(payload)
        return payload

    def player(self, name):
        return self.request("POST", "/players", body={"name": name}, status=201)

    def start_duel(self, host, joiner):
        state = self.request("POST", "/duels", host, status=201)
        self.assertEqual(set(state), STATE_KEYS)
        self.assertEqual(state["status"], "waiting")
        duel = f"/duels/{state['id']}"

        lobby = self.request("GET", "/lobby", joiner)
        self.assertEqual(lobby, {"duels": [{
            "id": state["id"],
            "host": {"playerId": host["playerId"], "name": host["name"]},
        }]})

        state = self.request("POST", f"{duel}/join", joiner)
        self.assertEqual(set(state), STATE_KEYS)
        self.assertEqual(state["status"], "setup")
        self.assertEqual(self.request("GET", "/lobby", joiner), {"duels": []})

        for player, code in ((host, HOST_CODE), (joiner, JOINER_CODE)):
            state = self.request(
                "POST", f"{duel}/secret", player, {"secret": code}
            )
            self.assertEqual(set(state), STATE_KEYS)
        self.assertEqual(state["status"], "in_progress")
        self.assertEqual(state["turn"], joiner["playerId"])
        return duel

    def guess(self, duel, player, code, status=200):
        return self.request(
            "POST", f"{duel}/guesses", player, {"guess": code}, status
        )

    def assert_no_secrets(self):
        for payload in self.seen:
            text = json.dumps(payload)
            self.assertNotIn("secrets", payload)
            self.assertNotIn(json.dumps(HOST_CODE), text)
            self.assertNotIn(json.dumps(JOINER_CODE), text)

    def test_whole_duel_and_nothing_revealed_early(self):
        host, joiner = self.player("Ann"), self.player("Ben")
        duel = self.start_duel(host, joiner)
        self.guess(duel, host, MISS, status=409)
        result = self.guess(duel, joiner, MISS)
        self.assertEqual(set(result), GUESS_KEYS)
        self.assertEqual(result["turn"], host["playerId"])
        self.assertEqual(result["guessesLeft"], 7)
        state = self.request("GET", duel, host)
        self.assertEqual(set(state), STATE_KEYS)
        self.assertEqual(
            set(state["players"][0]),
            {"playerId", "name", "secretSet", "guesses"},
        )
        self.assert_no_secrets()

        self.guess(duel, host, MISS)
        # The joiner cracks the host's code; the host still has one guess.
        result = self.guess(duel, joiner, HOST_CODE)
        self.assertEqual(result["status"], "in_progress")
        self.assertEqual(result["turn"], host["playerId"])
        self.assertNotIn("secrets", self.request("GET", duel, host))

        result = self.guess(duel, host, MISS)
        self.assertEqual(set(result), GUESS_KEYS)
        self.assertEqual(result["status"], "finished")
        self.assertIsNone(result["turn"])

        for player in (host, joiner):
            state = self.request("GET", duel, player)
            self.assertEqual(set(state), STATE_KEYS | {"secrets"})
            self.assertEqual(state["winner"], joiner["playerId"])
            self.assertFalse(state["draw"])
            self.assertEqual(state["secrets"], {
                host["playerId"]: HOST_CODE,
                joiner["playerId"]: JOINER_CODE,
            })
        self.guess(duel, joiner, MISS, status=409)

    def test_two_duels_do_not_affect_each_other(self):
        first = [self.player("Ann"), self.player("Ben")]
        second = [self.player("Cat"), self.player("Dan")]
        one = self.start_duel(*first)
        two = self.start_duel(*second)
        before = self.request("GET", two, second[0])
        self.guess(one, first[1], MISS)
        self.assertEqual(self.request("GET", two, second[0]), before)
        self.request("GET", two, first[0], status=403)
        self.guess(two, second[1], MISS)


if __name__ == "__main__":
    unittest.main()
