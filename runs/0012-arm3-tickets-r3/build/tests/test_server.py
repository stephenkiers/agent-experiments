import http.client
import json
import socket
import threading
import unittest
from unittest import mock

from codeduel.api import Api
from codeduel.server import Handler, make_server
from codeduel.store import GameStore

SECRET = ["red", "blue", "green", "yellow"]
WRONG = ["purple"] * 4
UNREADABLE = {"error": "We couldn't read your guess. Please try again."}


class ServerTest(unittest.TestCase):
    def setUp(self):
        quiet = mock.patch.object(Handler, "log_message")
        quiet.start()
        self.addCleanup(quiet.stop)
        self.api = Api(GameStore(secret_factory=lambda: tuple(SECRET)))
        self.server = make_server(0, self.api, host="127.0.0.1")
        thread = threading.Thread(target=self.server.serve_forever)
        thread.start()
        self.addCleanup(thread.join)
        self.addCleanup(self.server.server_close)
        self.addCleanup(self.server.shutdown)

    def request(self, method, path, body=None, headers={}):
        connection = http.client.HTTPConnection(
            *self.server.server_address, timeout=5)
        self.addCleanup(connection.close)
        connection.request(method, path, body, headers)
        response = connection.getresponse()
        data = response.read()
        if method == "HEAD":
            return response.status, data
        self.assertEqual(response.getheader("Content-Type"),
                         "application/json")
        self.assertEqual(int(response.getheader("Content-Length")), len(data))
        return response.status, json.loads(data)

    def raw(self, data):
        with socket.create_connection(self.server.server_address, 5) as sock:
            sock.sendall(data)
            sock.shutdown(socket.SHUT_WR)
            with sock.makefile("rb") as reply:
                head, _, body = reply.read().partition(b"\r\n\r\n")
        return int(head.split()[1]), json.loads(body)

    def new_game(self):
        status, game = self.request("POST", "/games")
        self.assertEqual(status, 201)
        return game["id"]

    def guess(self, game_id, colours):
        return self.request("POST", "/games/%s/guesses" % game_id,
                            json.dumps({"guess": colours}))

    def test_authorization_header_reaches_the_api(self):
        self.api._routes += (
            (r"/whoami", "GET",
             lambda player, body: (200, {"name": player.name}), True),)
        status, player = self.request("POST", "/players", '{"name": "Ana"}')
        self.assertEqual(status, 201)
        headers = {"Authorization": "Bearer " + player["token"]}
        self.assertEqual(self.request("GET", "/whoami", headers=headers),
                         (200, {"name": "Ana"}))
        self.assertEqual(self.request("GET", "/whoami")[0], 401)

    def test_duel(self):
        headers = []
        for name in ("Ana", "Ben"):
            player = self.request("POST", "/players",
                                  json.dumps({"name": name}))[1]
            headers.append({"Authorization": "Bearer " + player["token"]})
        host, joiner = headers
        status, duel = self.request("POST", "/duels", headers=host)
        self.assertEqual(status, 201)
        path = "/duels/" + duel["id"]
        lobby = self.request("GET", "/lobby", headers=joiner)[1]
        self.assertEqual([d["id"] for d in lobby["duels"]], [duel["id"]])
        self.assertEqual(
            self.request("POST", path + "/join", headers=joiner)[0], 200)
        for who in headers:
            self.assertEqual(self.request(
                "POST", path + "/secret",
                json.dumps({"secret": SECRET}), who)[0], 200)
        for who in (joiner, host):
            status, result = self.request(
                "POST", path + "/guesses",
                json.dumps({"guess": SECRET}), who)
            self.assertEqual(status, 200)
        self.assertEqual(result["status"], "finished")
        view = self.request("GET", path, headers=host)[1]
        self.assertTrue(view["draw"])
        self.assertEqual(len(view["secrets"]), 2)

    def test_health(self):
        self.assertEqual(self.request("GET", "/health")[0], 200)

    def test_win(self):
        game_id = self.new_game()
        status, result = self.guess(game_id, WRONG)
        self.assertEqual((status, result["status"]), (200, "in_progress"))
        self.assertNotIn("secret", result)
        status, result = self.guess(game_id, SECRET)
        self.assertEqual((status, result["status"]), (200, "won"))
        status, game = self.request("GET", "/games/%s" % game_id)
        self.assertEqual(status, 200)
        self.assertEqual([turn["guess"] for turn in game["guesses"]],
                         [WRONG, SECRET])
        self.assertEqual(game["secret"], SECRET)
        self.assertEqual(self.guess(game_id, SECRET)[0], 409)

    def test_loss_after_eight_guesses(self):
        game_id = self.new_game()
        for _ in range(8):
            status, result = self.guess(game_id, WRONG)
            self.assertEqual(status, 200)
        self.assertEqual((result["status"], result["guessesLeft"]), ("lost", 0))
        self.assertEqual(result["secret"], SECRET)

    def test_errors(self):
        self.assertEqual(self.request("GET", "/games/nope")[0], 404)
        self.assertEqual(self.guess(self.new_game(), ["pink"] * 4)[0], 400)
        self.assertEqual(self.request("PUT", "/games")[0], 405)

    def test_oversized_body(self):
        self.assertEqual(self.request("POST", "/games", b"x" * 500_000),
                         (400, UNREADABLE))

    def test_unreadable_framing(self):
        for headers in (b"Content-Length: abc", b"Content-Length: -1",
                        b"Transfer-Encoding: chunked", b"Content-Length: 5"):
            with self.subTest(headers=headers):
                request = b"POST /games HTTP/1.1\r\n" + headers + b"\r\n\r\n"
                self.assertEqual(self.raw(request), (400, UNREADABLE))

    def test_standard_library_errors_are_json(self):
        for request, expected in ((b"TRACE / HTTP/1.1\r\n\r\n", 501),
                                  (b"nonsense\r\n\r\n", 400)):
            with self.subTest(request=request):
                status, body = self.raw(request)
                self.assertEqual(status, expected)
                self.assertIn("error", body)

    def test_head_has_no_body(self):
        status, data = self.request("HEAD", "/health")
        self.assertEqual((status, data), (501, b""))

    def test_api_failure_is_500(self):
        with mock.patch.object(self.api, "handle", side_effect=RuntimeError):
            self.assertEqual(
                self.request("GET", "/health"),
                (500, {"error": "Something went wrong. Please try again."}))


if __name__ == "__main__":
    unittest.main()
