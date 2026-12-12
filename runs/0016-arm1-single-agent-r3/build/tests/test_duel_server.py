import json
import threading
import unittest
from http.client import HTTPConnection

from codeduel.server import Handler, create_server

HOST_SECRET = ["red", "red", "blue", "green"]
JOINER_SECRET = ["orange", "yellow", "yellow", "blue"]


class DuelServerTest(unittest.TestCase):
    def setUp(self):
        Handler.log_message = lambda *args: None
        self.server = create_server("127.0.0.1", 0)
        threading.Thread(target=self.server.serve_forever, daemon=True).start()
        self.addCleanup(self.server.server_close)
        self.addCleanup(self.server.shutdown)

    def call(self, method, path, player=None, body=None):
        connection = HTTPConnection(*self.server.server_address, timeout=5)
        headers = {"Authorization": f"Bearer {player['token']}"} if player else {}
        connection.request(method, path, None if body is None else json.dumps(body), headers)
        response = connection.getresponse()
        result = response.status, json.loads(response.read())
        connection.close()
        return result

    def player(self, name):
        status, player = self.call("POST", "/players", body={"name": name})
        self.assertEqual(status, 201)
        return player

    def test_full_duel(self):
        host, joiner, other = self.player("Ann"), self.player("Ben"), self.player("Cat")
        status, duel = self.call("POST", "/duels", host)
        self.assertEqual((status, duel["status"]), (201, "waiting"))
        url = f"/duels/{duel['id']}"
        entry = {"id": duel["id"], "host": {"playerId": host["playerId"], "name": "Ann"}, "difficulty": "normal"}
        self.assertEqual(self.call("GET", "/lobby", joiner), (200, {"duels": [entry]}))
        self.assertEqual(self.call("POST", url + "/join", host)[0], 409)
        self.assertEqual(self.call("POST", url + "/join", joiner)[1]["status"], "setup")
        self.assertEqual(self.call("POST", url + "/join", other)[0], 409)
        self.assertEqual(self.call("GET", "/lobby", other)[1], {"duels": []})

        seen = []
        for player, secret in ((host, HOST_SECRET), (joiner, JOINER_SECRET)):
            status, state = self.call("POST", url + "/secret", player, {"secret": secret})
            self.assertEqual(status, 200)
            seen.append(state)
        self.assertEqual((state["status"], state["turn"]), ("in_progress", joiner["playerId"]))

        status, result = self.call("POST", url + "/guesses", joiner, {"guess": HOST_SECRET})
        self.assertEqual(
            result,
            {
                "feedback": {"exact": 4, "partial": 0},
                "status": "in_progress",
                "turn": host["playerId"],
                "guessesLeft": 7,
            },
        )
        seen.append(self.call("GET", url, host)[1])
        for state in seen:
            self.assertNotIn("secrets", state)

        result = self.call("POST", url + "/guesses", host, {"guess": ["purple"] * 4})[1]
        self.assertEqual((result["status"], result["turn"]), ("finished", None))
        state = self.call("GET", url, host)[1]
        self.assertEqual((state["winner"], state["draw"]), (joiner["playerId"], False))
        self.assertEqual(
            state["secrets"],
            {host["playerId"]: HOST_SECRET, joiner["playerId"]: JOINER_SECRET},
        )
        self.assertEqual([p["playerId"] for p in state["players"]], [host["playerId"], joiner["playerId"]])

    def test_forfeit(self):
        host, joiner, other = self.player("Ann"), self.player("Ben"), self.player("Cat")
        url = f"/duels/{self.call('POST', '/duels', host)[1]['id']}"
        self.assertIsNone(self.call("GET", url, host)[1]["forfeitedBy"])
        self.assertEqual(self.call("POST", url + "/forfeit", host)[0], 409)
        self.call("POST", url + "/join", joiner)
        self.call("POST", url + "/secret", host, {"secret": HOST_SECRET})
        self.assertEqual(self.call("POST", url + "/forfeit")[0], 401)
        self.assertEqual(self.call("POST", url + "/forfeit", other)[0], 403)
        self.assertEqual(self.call("POST", "/duels/nope/forfeit", host)[0], 404)

        status, state = self.call("POST", url + "/forfeit", joiner)
        self.assertEqual(status, 200)
        self.assertEqual(
            (state["status"], state["winner"], state["draw"], state["turn"], state["forfeitedBy"]),
            ("finished", host["playerId"], False, None, joiner["playerId"]),
        )
        self.assertEqual(state["secrets"], {host["playerId"]: HOST_SECRET})
        self.assertEqual(self.call("GET", url, host)[1], state)
        self.assertEqual(self.call("POST", url + "/forfeit", host)[0], 409)
        self.assertEqual(self.call("POST", url + "/secret", joiner, {"secret": HOST_SECRET})[0], 409)

    def test_errors(self):
        host, other = self.player("Ann"), self.player("Cat")
        url = f"/duels/{self.call('POST', '/duels', host)[1]['id']}"
        for method, path in (
            ("GET", "/lobby"),
            ("POST", "/duels"),
            ("GET", url),
            ("POST", url + "/join"),
            ("POST", url + "/secret"),
            ("POST", url + "/guesses"),
            ("POST", url + "/forfeit"),
        ):
            for caller in (None, {"token": "nope"}):
                with self.subTest(path=path, caller=caller):
                    self.assertEqual(self.call(method, path, caller)[0], 401)
        self.assertEqual(self.call("GET", url, other)[0], 403)
        self.assertEqual(self.call("POST", url + "/secret", other)[0], 403)
        self.assertEqual(self.call("POST", url + "/guesses", other)[0], 403)
        self.assertEqual(self.call("GET", "/duels/nope", host)[0], 404)
        self.assertEqual(self.call("POST", "/duels/nope/join", host)[0], 404)
        self.assertEqual(self.call("POST", url + "/guesses", host)[0], 409)
        for body in (None, [], {}, {"name": "  "}, {"name": ""}):
            with self.subTest(body=body):
                self.assertEqual(self.call("POST", "/players", body=body)[0], 400)


if __name__ == "__main__":
    unittest.main()
