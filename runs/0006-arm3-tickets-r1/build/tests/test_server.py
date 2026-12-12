import http.client
import json
import threading
import unittest
from unittest import mock

from codeduel.registry import GameRegistry
from codeduel.server import make_server

SECRET = ("red", "blue", "green", "yellow")


class ServerTest(unittest.TestCase):
    def setUp(self):
        registry = GameRegistry(secret_factory=lambda: SECRET)
        self.server = make_server(0, registry, host="127.0.0.1")
        thread = threading.Thread(target=self.server.serve_forever)
        thread.start()
        self.addCleanup(thread.join)
        self.addCleanup(self.server.server_close)
        self.addCleanup(self.server.shutdown)
        # Keep the request log out of the test output.
        patcher = mock.patch("codeduel.server.Handler.log_message")
        patcher.start()
        self.addCleanup(patcher.stop)

    def request(self, method, path, body=None, headers=None):
        connection = http.client.HTTPConnection(
            "127.0.0.1", self.server.server_port, timeout=5
        )
        self.addCleanup(connection.close)
        connection.request(method, path, body=body, headers=headers or {})
        response = connection.getresponse()
        data = response.read()
        self.assertEqual(response.getheader("Content-Type"), "application/json")
        self.assertEqual(int(response.getheader("Content-Length")), len(data))
        return response.status, json.loads(data)

    def guess(self, game_id, colours):
        body = json.dumps({"guess": list(colours)})
        return self.request("POST", f"/games/{game_id}/guesses", body)

    def assert_error(self, status, response):
        self.assertEqual(response[0], status)
        self.assertEqual(list(response[1]), ["error"])

    def test_health(self):
        self.assertEqual(self.request("GET", "/health")[0], 200)

    def test_new_game_with_empty_body_or_empty_object(self):
        for body in (None, "{}"):
            status, game = self.request("POST", "/games", body)
            self.assertEqual(status, 201)
            self.assertEqual(game["status"], "in_progress")
            self.assertNotIn("secret", game)

    def test_game_played_to_a_win(self):
        game_id = self.request("POST", "/games")[1]["id"]

        status, result = self.guess(game_id, ["purple"] * 4)
        self.assertEqual(status, 200)
        self.assertEqual(result["status"], "in_progress")

        status, result = self.guess(game_id, SECRET)
        self.assertEqual(status, 200)
        self.assertEqual(result["status"], "won")
        self.assertEqual(result["feedback"], {"exact": 4, "partial": 0})
        self.assertEqual(result["secret"], list(SECRET))

        status, game = self.request("GET", f"/games/{game_id}")
        self.assertEqual(status, 200)
        self.assertEqual(game["status"], "won")
        self.assertEqual(len(game["guesses"]), 2)
        self.assertEqual(game["secret"], list(SECRET))

        self.assert_error(409, self.guess(game_id, SECRET))

    def test_guess_errors(self):
        game_id = self.request("POST", "/games")[1]["id"]
        self.assert_error(400, self.guess(game_id, ["red"]))
        self.assert_error(404, self.guess("nope", SECRET))
        self.assert_error(404, self.request("GET", "/games/nope"))

    def test_unknown_path(self):
        self.assert_error(404, self.request("GET", "/nope"))

    def test_unsupported_method(self):
        self.assert_error(501, self.request("PUT", "/games"))

    def test_bad_content_length(self):
        # No body is sent: the server must answer without waiting for one.
        for length in ("10001", "-1", "ten", "9" * 5000):
            headers = {"Content-Length": length}
            self.assert_error(
                400, self.request("POST", "/games", headers=headers)
            )

    def test_unexpected_exception(self):
        with mock.patch("codeduel.server.handle", side_effect=RuntimeError):
            with self.assertLogs(level="ERROR"):
                self.assert_error(500, self.request("GET", "/health"))


if __name__ == "__main__":
    unittest.main()
