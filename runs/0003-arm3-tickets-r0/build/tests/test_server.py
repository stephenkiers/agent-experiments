import contextlib
import http.client
import io
import json
import socket
import threading
import unittest
from unittest import mock

from codeduel import api
from codeduel.server import make_server
from codeduel.store import GameStore

SECRET = ("red", "blue", "green", "yellow")


class ServerTest(unittest.TestCase):
    def setUp(self):
        quiet = mock.patch("codeduel.server._Handler.log_message")
        quiet.start()
        self.addCleanup(quiet.stop)
        store = GameStore(new_secret=lambda: SECRET)
        self.server = make_server(0, store, host="127.0.0.1")
        self.port = self.server.server_address[1]
        thread = threading.Thread(target=self.server.serve_forever)
        thread.start()
        self.addCleanup(thread.join)
        self.addCleanup(self.server.server_close)
        self.addCleanup(self.server.shutdown)

    def request(self, method, path, body=None, headers={}):
        connection = http.client.HTTPConnection(
            "127.0.0.1", self.port, timeout=5)
        self.addCleanup(connection.close)
        connection.request(method, path, body, headers)
        return self.read(connection.getresponse())

    def raw(self, data):
        with socket.create_connection(("127.0.0.1", self.port), 5) as sock:
            sock.sendall(data)
            sock.shutdown(socket.SHUT_WR)
            response = http.client.HTTPResponse(sock)
            response.begin()
            return self.read(response)

    def read(self, response):
        data = response.read()
        self.assertEqual(response.getheader("Content-Type"),
                         "application/json")
        self.assertEqual(response.getheader("Content-Length"), str(len(data)))
        return response.status, json.loads(data)

    def guess(self, game_id, colours):
        return self.request("POST", f"/games/{game_id}/guesses",
                            json.dumps({"guess": list(colours)}))

    def assert_error(self, expected, result):
        status, payload = result
        self.assertEqual(status, expected)
        self.assertEqual(list(payload), ["error"])

    def assert_still_serving(self):
        self.assertEqual(self.request("GET", "/health")[0], 200)

    def test_health(self):
        self.assert_still_serving()

    def test_play_a_game(self):
        status, game = self.request("POST", "/games")
        self.assertEqual(status, 201)
        self.assertEqual(game["guessesLeft"], 8)
        self.assertNotIn("secret", game)

        status, result = self.guess(game["id"], ["purple"] * 4)
        self.assertEqual(status, 200)
        self.assertEqual(result, {"feedback": {"exact": 0, "partial": 0},
                                  "status": "in_progress", "guessesLeft": 7})

        status, result = self.guess(game["id"], SECRET)
        self.assertEqual(status, 200)
        self.assertEqual(result["status"], "won")
        self.assertEqual(result["secret"], list(SECRET))

        status, state = self.request("GET", f"/games/{game['id']}")
        self.assertEqual(status, 200)
        self.assertEqual(state["status"], "won")
        self.assertEqual(len(state["guesses"]), 2)
        self.assertEqual(state["secret"], list(SECRET))

        self.assert_error(409, self.guess(game["id"], SECRET))

    def test_bad_guess_and_unknown_game(self):
        game_id = self.request("POST", "/games")[1]["id"]
        self.assert_error(400, self.guess(game_id, ["pink"] * 4))
        self.assert_error(404, self.guess("nope", SECRET))
        self.assert_error(404, self.request("GET", "/games/nope"))

    def test_create_with_empty_body_or_empty_object(self):
        for body in (b"", b"{}"):
            self.assertEqual(self.request("POST", "/games", body)[0], 201)

    def test_every_listed_method_reaches_the_api(self):
        for method in ("PUT", "PATCH", "DELETE", "OPTIONS"):
            status, payload = self.request(method, "/games")
            self.assertEqual(status, 404)
            self.assertEqual(payload["error"], "We can't find that page.")

    def test_bad_content_length(self):
        for value in (b"abc", b"-1", b"+1", b"1_0", b"10001", b"9" * 5000):
            with self.subTest(value=value[:10]):
                self.assert_error(400, self.raw(
                    b"POST /games HTTP/1.0\r\nContent-Length: "
                    + value + b"\r\n\r\n"))
        self.assert_still_serving()

    def test_oversized_body_still_gets_the_reply(self):
        self.assert_error(400, self.request("POST", "/games", b"x" * 200_000))
        self.assert_still_serving()

    def test_short_body_and_transfer_encoding(self):
        self.assert_error(400, self.raw(
            b"POST /games HTTP/1.0\r\nContent-Length: 5\r\n\r\n{}"))
        self.assert_error(400, self.raw(
            b"POST /games HTTP/1.0\r\nTransfer-Encoding: chunked\r\n\r\n"
            b"0\r\n\r\n"))
        self.assert_still_serving()

    def test_standard_library_errors_are_json(self):
        self.assert_error(501, self.request("BREW", "/games", b"{}"))
        self.assert_error(400, self.raw(b"nonsense\r\n\r\n"))
        self.assert_still_serving()

    def test_unexpected_exception(self):
        log = io.StringIO()
        with mock.patch.object(api, "handle", side_effect=RuntimeError("boom")):
            with contextlib.redirect_stderr(log):
                status, payload = self.request("GET", "/health")
        self.assertEqual(status, 500)
        self.assertEqual(payload, {
            "error": "Something went wrong. Please try again."})
        self.assertIn("boom", log.getvalue())
        self.assert_still_serving()

    def call(self, token, method, path, payload=None):
        headers = {"Authorization": f"Bearer {token}"} if token else {}
        body = None if payload is None else json.dumps(payload)
        return self.request(method, path, body, headers)

    def register(self, name):
        status, player = self.call(None, "POST", "/players", {"name": name})
        self.assertEqual(status, 201)
        self.assertEqual(player["name"], name)
        return player

    def start_duel(self, host, joiner):
        status, duel = self.call(host["token"], "POST", "/duels")
        self.assertEqual((status, duel["status"]), (201, "waiting"))
        path = f"/duels/{duel['id']}"
        status, lobby = self.call(joiner["token"], "GET", "/lobby")
        self.assertEqual(status, 200)
        self.assertIn(
            {"id": duel["id"], "host": {"playerId": host["playerId"],
                                        "name": host["name"]}},
            lobby["duels"])
        status, duel = self.call(joiner["token"], "POST", path + "/join")
        self.assertEqual((status, duel["status"]), (200, "setup"))
        self.assertNotIn("secrets", duel)
        return path

    def set_secret(self, player, path, colours):
        status, duel = self.call(player["token"], "POST", path + "/secret",
                                 {"secret": colours})
        self.assertEqual(status, 200)
        self.assertNotIn("secrets", duel)
        return duel

    def duel_guess(self, player, path, colours):
        return self.call(player["token"], "POST", path + "/guesses",
                         {"guess": colours})

    def test_play_a_duel(self):
        host = self.register("Zoë 👩‍🚀")
        joiner = self.register("Renée")
        path = self.start_duel(host, joiner)
        red, blue = ["red"] * 4, ["blue"] * 4
        self.set_secret(host, path, red)
        duel = self.set_secret(joiner, path, blue)
        self.assertEqual(duel["status"], "in_progress")
        self.assertEqual(duel["turn"], joiner["playerId"])
        self.assertEqual([p["name"] for p in duel["players"]],
                         [host["name"], joiner["name"]])

        self.assert_error(409, self.duel_guess(host, path, blue))
        self.assert_error(400, self.duel_guess(joiner, path, ["pink"] * 4))
        for player, colours, state in ((joiner, red, "in_progress"),
                                       (host, red, "finished")):
            status, duel = self.call(player["token"], "GET", path)
            self.assertEqual(status, 200)
            self.assertNotIn("secrets", duel)
            status, result = self.duel_guess(player, path, colours)
            self.assertEqual((status, result["status"]), (200, state))
            self.assertNotIn("secrets", result)

        for player in (host, joiner):
            status, duel = self.call(player["token"], "GET", path)
            self.assertEqual(status, 200)
            self.assertEqual(duel["winner"], joiner["playerId"])
            self.assertFalse(duel["draw"])
            self.assertEqual(duel["secrets"], {host["playerId"]: red,
                                               joiner["playerId"]: blue})

    def test_duel_errors(self):
        host, joiner, other = map(self.register, ("Ann", "Ben", "Cat"))
        path = self.start_duel(host, joiner)
        self.assert_error(401, self.call(None, "GET", path))
        self.assert_error(401, self.call(None, "GET", "/lobby"))
        self.assert_error(403, self.call(other["token"], "GET", path))
        self.assert_error(404, self.call(host["token"], "GET", "/duels/nope"))
        self.assert_error(409, self.call(other["token"], "POST",
                                         path + "/join"))
        self.assert_error(400, self.call(host["token"], "POST",
                                         path + "/secret", {"secret": []}))
        self.assert_error(400, self.call(None, "POST", "/players",
                                         {"name": " "}))

    def test_two_duels_and_practice_at_once(self):
        ann, ben, cat, dan = map(self.register, ("Ann", "Ben", "Cat", "Dan"))
        first = self.start_duel(ann, ben)
        second = self.start_duel(cat, dan)
        for player, path in ((ann, first), (ben, first),
                             (cat, second), (dan, second)):
            self.set_secret(player, path, list(SECRET))
        before = self.call(cat["token"], "GET", second)

        game_id = self.request("POST", "/games")[1]["id"]
        self.assertEqual(self.duel_guess(ben, first, ["purple"] * 4)[0], 200)
        self.assertEqual(self.guess(game_id, SECRET)[1]["status"], "won")

        self.assertEqual(self.call(cat["token"], "GET", second), before)
        self.assertEqual(self.duel_guess(dan, second, list(SECRET))[0], 200)


if __name__ == "__main__":
    unittest.main()
