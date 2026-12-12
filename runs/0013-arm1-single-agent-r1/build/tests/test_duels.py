"""Checks the milestone 2 contract (CONTRACT-M2.md): players, lobby, duels, secrecy.

Runs the real request handler over an in-process socket pair, so no TCP port is needed.
Run from the repository root:  python3 -m unittest discover -s tests
"""

import json
import os
import socket
import sys
import threading
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from codeduel.duels import DuelStore  # noqa: E402
from codeduel.game import GameStore  # noqa: E402
from codeduel.players import PlayerStore  # noqa: E402
from codeduel.server import Handler  # noqa: E402

RBGY = ["red", "blue", "green", "yellow"]
WRONG = ["orange", "orange", "orange", "orange"]


class App:
    """One server's worth of state, plus a helper that sends HTTP requests to it."""

    def __init__(self):
        self.store = GameStore()
        self.players = PlayerStore()
        self.duels = DuelStore()

    def call(self, method, path, body=None, token=None):
        if body is None:
            raw = b""
        elif isinstance(body, str):
            raw = body.encode()
        else:
            raw = json.dumps(body).encode()
        auth = f"Authorization: Bearer {token}\r\n" if token is not None else ""
        head = (
            f"{method} {path} HTTP/1.0\r\n"
            f"Content-Type: application/json\r\n"
            f"{auth}"
            f"Content-Length: {len(raw)}\r\n\r\n"
        ).encode()

        client, server_sock = socket.socketpair()

        def serve():
            handler_cls = type(
                "H", (Handler,), {"store": self.store, "players": self.players, "duels": self.duels}
            )
            try:
                handler_cls(server_sock, ("test", 0), None)
            finally:
                server_sock.close()

        t = threading.Thread(target=serve)
        t.start()
        client.sendall(head + raw)
        data = b""
        while True:
            chunk = client.recv(65536)
            if not chunk:
                break
            data += chunk
        client.close()
        t.join()
        status = int(data.split(b" ", 2)[1])
        return status, json.loads(data.split(b"\r\n\r\n", 1)[1])

    def player(self, name):
        status, body = self.call("POST", "/players", {"name": name})
        assert status == 201, body
        return body

    def open_duel(self, host):
        status, body = self.call("POST", "/duels", token=host["token"])
        assert status == 201, body
        return body["id"]

    def duel_in_progress(self):
        """Return (duel id, host, guest) with both secrets set: host secret RBGY, guest secret BGYR."""
        host = self.player("Ada")
        guest = self.player("Ben")
        duel_id = self.open_duel(host)
        self.call("POST", f"/duels/{duel_id}/join", token=guest["token"])
        self.call("POST", f"/duels/{duel_id}/secret", {"secret": RBGY}, token=host["token"])
        self.call("POST", f"/duels/{duel_id}/secret", {"secret": ["blue", "green", "yellow", "red"]}, token=guest["token"])
        return duel_id, host, guest


class PlayerTests(unittest.TestCase):
    def setUp(self):
        self.app = App()

    def test_create_player_shape(self):
        status, body = self.app.call("POST", "/players", {"name": "Ada"})
        self.assertEqual(status, 201)
        self.assertEqual(set(body), {"playerId", "token", "name"})
        self.assertEqual(body["name"], "Ada")
        self.assertTrue(body["token"])

    def test_name_must_be_1_to_20_characters(self):
        self.assertEqual(self.app.call("POST", "/players", {"name": ""})[0], 400)
        self.assertEqual(self.app.call("POST", "/players", {"name": "   "})[0], 400)
        self.assertEqual(self.app.call("POST", "/players", {})[0], 400)
        self.assertEqual(self.app.call("POST", "/players", {"name": 5})[0], 400)
        self.assertEqual(self.app.call("POST", "/players", {"name": "x" * 21})[0], 400)
        self.assertEqual(self.app.call("POST", "/players", {"name": "x" * 20})[0], 201)

    def test_endpoints_need_a_known_token(self):
        duel_id = self.app.open_duel(self.app.player("Ada"))
        for method, path in (
            ("GET", "/lobby"),
            ("POST", "/duels"),
            ("GET", f"/duels/{duel_id}"),
            ("POST", f"/duels/{duel_id}/join"),
            ("POST", f"/duels/{duel_id}/secret"),
            ("POST", f"/duels/{duel_id}/guesses"),
        ):
            with self.subTest(method=method, path=path):
                self.assertEqual(self.app.call(method, path, {"secret": RBGY, "guess": RBGY})[0], 401)
                self.assertEqual(self.app.call(method, path, {"secret": RBGY, "guess": RBGY}, token="nope")[0], 401)


class LobbyTests(unittest.TestCase):
    def setUp(self):
        self.app = App()

    def test_waiting_duels_are_listed_and_joined_ones_are_not(self):
        ada = self.app.player("Ada")
        ben = self.app.player("Ben")
        cy = self.app.player("Cy")
        first = self.app.open_duel(ada)
        second = self.app.open_duel(cy)
        status, body = self.app.call("GET", "/lobby", token=ben["token"])
        self.assertEqual(status, 200)
        self.assertEqual(
            body["duels"],
            [
                {"id": first, "host": {"playerId": ada["playerId"], "name": "Ada"}},
                {"id": second, "host": {"playerId": cy["playerId"], "name": "Cy"}},
            ],
        )
        self.app.call("POST", f"/duels/{first}/join", token=ben["token"])
        ids = [d["id"] for d in self.app.call("GET", "/lobby", token=ben["token"])[1]["duels"]]
        self.assertEqual(ids, [second])


class DuelLifecycleTests(unittest.TestCase):
    def setUp(self):
        self.app = App()
        self.ada = self.app.player("Ada")
        self.ben = self.app.player("Ben")
        self.cy = self.app.player("Cy")

    def test_open_duel_is_waiting_with_host_first(self):
        status, body = self.app.call("POST", "/duels", token=self.ada["token"])
        self.assertEqual(status, 201)
        self.assertEqual(body["status"], "waiting")
        self.assertEqual(body["players"][0]["playerId"], self.ada["playerId"])
        self.assertEqual(body["maxGuesses"], 8)
        self.assertIsNone(body["turn"])
        self.assertIsNone(body["winner"])
        self.assertFalse(body["draw"])

    def test_join_moves_to_setup(self):
        duel_id = self.app.open_duel(self.ada)
        status, body = self.app.call("POST", f"/duels/{duel_id}/join", token=self.ben["token"])
        self.assertEqual(status, 200)
        self.assertEqual(body["status"], "setup")
        self.assertEqual([p["playerId"] for p in body["players"]], [self.ada["playerId"], self.ben["playerId"]])

    def test_join_conflicts(self):
        duel_id = self.app.open_duel(self.ada)
        self.assertEqual(self.app.call("POST", f"/duels/{duel_id}/join", token=self.ada["token"])[0], 409)
        self.app.call("POST", f"/duels/{duel_id}/join", token=self.ben["token"])
        self.assertEqual(self.app.call("POST", f"/duels/{duel_id}/join", token=self.cy["token"])[0], 409)

    def test_unknown_duel_is_404(self):
        self.assertEqual(self.app.call("POST", "/duels/nope/join", token=self.ben["token"])[0], 404)
        self.assertEqual(self.app.call("GET", "/duels/nope", token=self.ben["token"])[0], 404)

    def test_non_player_gets_403_on_duel_endpoints(self):
        duel_id = self.app.open_duel(self.ada)
        self.assertEqual(self.app.call("GET", f"/duels/{duel_id}", token=self.cy["token"])[0], 403)
        self.assertEqual(self.app.call("POST", f"/duels/{duel_id}/secret", {"secret": RBGY}, token=self.cy["token"])[0], 403)
        self.assertEqual(self.app.call("POST", f"/duels/{duel_id}/guesses", {"guess": RBGY}, token=self.cy["token"])[0], 403)

    def test_secret_rules(self):
        duel_id = self.app.open_duel(self.ada)
        # Not yet joined: no secret may be set.
        self.assertEqual(self.app.call("POST", f"/duels/{duel_id}/secret", {"secret": RBGY}, token=self.ada["token"])[0], 409)
        self.app.call("POST", f"/duels/{duel_id}/join", token=self.ben["token"])
        self.assertEqual(self.app.call("POST", f"/duels/{duel_id}/secret", {"secret": ["pink"] * 4}, token=self.ada["token"])[0], 400)
        self.assertEqual(self.app.call("POST", f"/duels/{duel_id}/secret", {"secret": RBGY[:3]}, token=self.ada["token"])[0], 400)
        self.assertEqual(self.app.call("POST", f"/duels/{duel_id}/secret", {}, token=self.ada["token"])[0], 400)
        status, body = self.app.call("POST", f"/duels/{duel_id}/secret", {"secret": RBGY}, token=self.ada["token"])
        self.assertEqual(status, 200)
        self.assertEqual(body["status"], "setup")
        self.assertTrue(body["players"][0]["secretSet"])
        self.assertFalse(body["players"][1]["secretSet"])
        self.assertNotIn("secrets", body)
        # Setting it again is a conflict.
        self.assertEqual(self.app.call("POST", f"/duels/{duel_id}/secret", {"secret": RBGY}, token=self.ada["token"])[0], 409)

    def test_both_secrets_start_the_duel_with_host_first(self):
        duel_id = self.app.open_duel(self.ada)
        self.app.call("POST", f"/duels/{duel_id}/join", token=self.ben["token"])
        self.app.call("POST", f"/duels/{duel_id}/secret", {"secret": RBGY}, token=self.ada["token"])
        status, body = self.app.call("POST", f"/duels/{duel_id}/secret", {"secret": RBGY}, token=self.ben["token"])
        self.assertEqual(status, 200)
        self.assertEqual(body["status"], "in_progress")
        self.assertEqual(body["turn"], self.ada["playerId"])
        self.assertNotIn("secrets", body)
        # Secrets may not be set once the duel is in progress.
        self.assertEqual(self.app.call("POST", f"/duels/{duel_id}/secret", {"secret": RBGY}, token=self.ben["token"])[0], 409)


class DuelPlayTests(unittest.TestCase):
    def setUp(self):
        self.app = App()

    def test_guesses_alternate_and_are_scored_against_the_other_secret(self):
        duel_id, host, guest = self.app.duel_in_progress()
        # The host goes first, so the guest is refused until it is their turn.
        self.assertEqual(self.app.call("POST", f"/duels/{duel_id}/guesses", {"guess": RBGY}, token=guest["token"])[0], 409)
        # Scored against the guest's secret BGYR: all four pegs right, so this host wins.
        status, resp = self.app.call("POST", f"/duels/{duel_id}/guesses", {"guess": ["blue", "green", "yellow", "red"]}, token=host["token"])
        self.assertEqual(status, 200)
        self.assertEqual(set(resp), {"feedback", "status", "turn", "guessesLeft"})
        self.assertEqual(resp["feedback"], {"exact": 4, "partial": 0})
        self.assertEqual(resp["status"], "finished")
        self.assertEqual(resp["turn"], None)
        self.assertEqual(resp["guessesLeft"], 7)

    def test_turn_passes_to_opponent(self):
        duel_id, host, guest = self.app.duel_in_progress()
        status, resp = self.app.call("POST", f"/duels/{duel_id}/guesses", {"guess": WRONG}, token=host["token"])
        self.assertEqual(status, 200)
        self.assertEqual(resp["status"], "in_progress")
        self.assertEqual(resp["turn"], guest["playerId"])
        self.assertEqual(resp["guessesLeft"], 7)
        self.assertEqual(self.app.call("POST", f"/duels/{duel_id}/guesses", {"guess": WRONG}, token=host["token"])[0], 409)
        status, resp = self.app.call("POST", f"/duels/{duel_id}/guesses", {"guess": WRONG}, token=guest["token"])
        self.assertEqual(resp["turn"], host["playerId"])

    def test_invalid_guess_is_400_and_does_not_use_a_turn(self):
        duel_id, host, guest = self.app.duel_in_progress()
        self.assertEqual(self.app.call("POST", f"/duels/{duel_id}/guesses", {"guess": ["pink"] * 4}, token=host["token"])[0], 400)
        self.assertEqual(self.app.call("POST", f"/duels/{duel_id}/guesses", {}, token=host["token"])[0], 400)
        status, body = self.app.call("GET", f"/duels/{duel_id}", token=host["token"])
        self.assertEqual(body["turn"], host["playerId"])
        self.assertEqual(body["players"][0]["guesses"], [])

    def test_guessing_before_in_progress_is_409(self):
        ada = self.app.player("Ada")
        ben = self.app.player("Ben")
        duel_id = self.app.open_duel(ada)
        self.app.call("POST", f"/duels/{duel_id}/join", token=ben["token"])
        self.assertEqual(self.app.call("POST", f"/duels/{duel_id}/guesses", {"guess": RBGY}, token=ada["token"])[0], 409)

    def test_winning_finishes_and_reveals_both_secrets(self):
        duel_id, host, guest = self.app.duel_in_progress()
        self.app.call("POST", f"/duels/{duel_id}/guesses", {"guess": WRONG}, token=host["token"])
        # Guest guesses the host's secret RBGY exactly, so the guest wins.
        status, resp = self.app.call("POST", f"/duels/{duel_id}/guesses", {"guess": RBGY}, token=guest["token"])
        self.assertEqual(status, 200)
        self.assertEqual(resp["feedback"], {"exact": 4, "partial": 0})
        self.assertEqual(resp["status"], "finished")
        self.assertIsNone(resp["turn"])
        status, body = self.app.call("GET", f"/duels/{duel_id}", token=host["token"])
        self.assertEqual(body["status"], "finished")
        self.assertEqual(body["winner"], guest["playerId"])
        self.assertFalse(body["draw"])
        self.assertIsNone(body["turn"])
        self.assertEqual(body["secrets"], {host["playerId"]: RBGY, guest["playerId"]: ["blue", "green", "yellow", "red"]})
        self.assertEqual(self.app.call("POST", f"/duels/{duel_id}/guesses", {"guess": RBGY}, token=host["token"])[0], 409)

    def test_both_out_of_guesses_is_a_draw(self):
        duel_id, host, guest = self.app.duel_in_progress()
        for _ in range(8):
            self.app.call("POST", f"/duels/{duel_id}/guesses", {"guess": WRONG}, token=host["token"])
            status, resp = self.app.call("POST", f"/duels/{duel_id}/guesses", {"guess": WRONG}, token=guest["token"])
        self.assertEqual(status, 200)
        self.assertEqual(resp["status"], "finished")
        self.assertEqual(resp["guessesLeft"], 0)
        status, body = self.app.call("GET", f"/duels/{duel_id}", token=host["token"])
        self.assertTrue(body["draw"])
        self.assertIsNone(body["winner"])
        self.assertEqual(len(body["players"][0]["guesses"]), 8)
        self.assertIn("secrets", body)

class SecrecyTests(unittest.TestCase):
    def setUp(self):
        self.app = App()

    def test_no_secret_is_revealed_before_the_duel_is_finished(self):
        duel_id, host, guest = self.app.duel_in_progress()
        secrets_by_player = [RBGY, ["blue", "green", "yellow", "red"]]
        responses = [
            self.app.call("GET", f"/duels/{duel_id}", token=host["token"])[1],
            self.app.call("GET", f"/duels/{duel_id}", token=guest["token"])[1],
            self.app.call("POST", f"/duels/{duel_id}/guesses", {"guess": WRONG}, token=host["token"])[1],
            self.app.call("POST", f"/duels/{duel_id}/secret", {"secret": RBGY}, token=host["token"])[1],
        ]
        for body in responses:
            self.assertNotIn("secrets", body)
            text = json.dumps(body)
            for code in secrets_by_player:
                self.assertNotIn(json.dumps(code), text)


if __name__ == "__main__":
    unittest.main()
