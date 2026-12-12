"""Checks the milestone 1 contract (CONTRACT-M1.md) and the scoring rules.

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

from codeduel.game import GameStore, score  # noqa: E402
from codeduel.server import Handler  # noqa: E402


def call(store, method, path, body=None):
    """Send one HTTP/1.0 request to the handler and return (status, parsed JSON body)."""
    if body is None:
        raw = b""
    elif isinstance(body, str):
        raw = body.encode()
    else:
        raw = json.dumps(body).encode()
    head = (
        f"{method} {path} HTTP/1.0\r\n"
        f"Content-Type: application/json\r\n"
        f"Content-Length: {len(raw)}\r\n\r\n"
    ).encode()

    client, server_sock = socket.socketpair()

    def serve():
        handler_cls = type("H", (Handler,), {"store": store})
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


RBGY = ["red", "blue", "green", "yellow"]


class ScoringTests(unittest.TestCase):
    def test_exact_win(self):
        self.assertEqual(score(RBGY, RBGY), (4, 0))

    def test_all_partial(self):
        self.assertEqual(score(RBGY, ["yellow", "green", "blue", "red"]), (0, 4))

    def test_repeated_secret_colours(self):
        self.assertEqual(score(["red", "red", "blue", "green"], ["red", "blue", "blue", "blue"]), (2, 0))

    def test_repeated_guess_colours_match_each_secret_peg_once(self):
        self.assertEqual(score(["red", "blue", "blue", "blue"], ["red", "red", "red", "red"]), (1, 0))
        self.assertEqual(score(["red", "red", "green", "green"], ["blue", "red", "red", "blue"]), (1, 1))


class ContractTests(unittest.TestCase):
    def setUp(self):
        self.store = GameStore()

    def test_health(self):
        status, body = call(self.store, "GET", "/health")
        self.assertEqual(status, 200)
        self.assertIsInstance(body, dict)

    def test_create_game_shape(self):
        for body in (None, {}):
            status, game = call(self.store, "POST", "/games", body)
            self.assertEqual(status, 201)
            self.assertEqual(set(game), {"id", "status", "maxGuesses", "guessesLeft", "guesses"})
            self.assertEqual(game["status"], "in_progress")
            self.assertEqual(game["maxGuesses"], 8)
            self.assertEqual(game["guessesLeft"], 8)
            self.assertEqual(game["guesses"], [])

    def test_guess_response(self):
        _, game = call(self.store, "POST", "/games")
        status, resp = call(self.store, "POST", f"/games/{game['id']}/guesses", {"guess": RBGY})
        self.assertEqual(status, 200)
        self.assertEqual(set(resp), {"feedback", "status", "guessesLeft"})
        self.assertEqual(set(resp["feedback"]), {"exact", "partial"})
        self.assertEqual(resp["status"], "in_progress")
        self.assertEqual(resp["guessesLeft"], 7)
        self.assertNotIn("secret", resp)

    def test_invalid_guesses_return_400(self):
        _, game = call(self.store, "POST", "/games")
        path = f"/games/{game['id']}/guesses"
        for bad in (
            {"guess": ["pink", "blue", "green", "yellow"]},
            {"guess": ["red"]},
            {"guess": ["red"] * 5},
            {"guess": "redbluegreenyellow"},
            {},
            "nope",
            "[1, 2]",
        ):
            with self.subTest(bad=bad):
                self.assertEqual(call(self.store, "POST", path, bad)[0], 400)
        # A rejected guess must not use up a turn.
        self.assertEqual(call(self.store, "GET", f"/games/{game['id']}")[1]["guessesLeft"], 8)

    def test_unknown_game_returns_404_with_error(self):
        status, body = call(self.store, "POST", "/games/nope/guesses", {"guess": ["red"] * 4})
        self.assertEqual(status, 404)
        self.assertIn("error", body)
        status, body = call(self.store, "GET", "/games/nope")
        self.assertEqual(status, 404)
        self.assertIn("error", body)

    def test_get_game_shape(self):
        _, game = call(self.store, "POST", "/games")
        call(self.store, "POST", f"/games/{game['id']}/guesses", {"guess": RBGY})
        status, body = call(self.store, "GET", f"/games/{game['id']}")
        self.assertEqual(status, 200)
        self.assertEqual(body["id"], game["id"])
        self.assertEqual(body["guesses"][0]["guess"], RBGY)
        self.assertEqual(set(body["guesses"][0]["feedback"]), {"exact", "partial"})
        self.assertNotIn("secret", body)

    def test_win_reveals_secret_and_blocks_further_guesses(self):
        _, game = call(self.store, "POST", "/games")
        gid = game["id"]
        secret = self.store.get(gid).secret
        status, resp = call(self.store, "POST", f"/games/{gid}/guesses", {"guess": secret})
        self.assertEqual(status, 200)
        self.assertEqual(resp["status"], "won")
        self.assertEqual(resp["feedback"], {"exact": 4, "partial": 0})
        self.assertEqual(resp["secret"], secret)
        self.assertEqual(call(self.store, "POST", f"/games/{gid}/guesses", {"guess": RBGY})[0], 409)
        status, body = call(self.store, "GET", f"/games/{gid}")
        self.assertEqual(body["status"], "won")
        self.assertEqual(body["secret"], secret)

    def test_running_out_of_guesses_loses_and_reveals_secret(self):
        _, game = call(self.store, "POST", "/games")
        gid = game["id"]
        secret = self.store.get(gid).secret
        wrong = ["red"] * 4 if secret != ["red"] * 4 else ["blue"] * 4
        resp = None
        for _ in range(8):
            _, resp = call(self.store, "POST", f"/games/{gid}/guesses", {"guess": wrong})
        self.assertEqual(resp["status"], "lost")
        self.assertEqual(resp["guessesLeft"], 0)
        self.assertEqual(resp["secret"], secret)
        self.assertEqual(call(self.store, "POST", f"/games/{gid}/guesses", {"guess": wrong})[0], 409)
        status, body = call(self.store, "GET", f"/games/{gid}")
        self.assertEqual(body["status"], "lost")
        self.assertEqual(len(body["guesses"]), 8)
        self.assertEqual(body["secret"], secret)

    def test_unknown_route(self):
        self.assertEqual(call(self.store, "GET", "/nope")[0], 404)


if __name__ == "__main__":
    unittest.main()
