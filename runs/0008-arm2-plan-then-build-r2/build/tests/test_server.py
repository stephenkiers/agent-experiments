import http.client
import json
import threading
import unittest
from unittest import mock

from codeduel.server import Server
from codeduel.store import Stores


class ServerTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.server = Server(("127.0.0.1", 0), Stores())
        threading.Thread(target=cls.server.serve_forever, daemon=True).start()

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()

    def setUp(self):
        quiet = mock.patch("codeduel.server.Handler.log_message")
        quiet.start()
        self.addCleanup(quiet.stop)

    def request(self, method, path, body=None, headers={}):
        connection = http.client.HTTPConnection(*self.server.server_address, timeout=5)
        self.addCleanup(connection.close)
        connection.request(method, path, body, headers)
        response = connection.getresponse()
        self.assertTrue(response.headers["Content-Type"].startswith("application/json"))
        data = response.read()
        return response.status, json.loads(data) if data else None

    def test_play_a_game(self):
        code, game = self.request("POST", "/games")
        self.assertEqual(code, 201)
        url = f"/games/{game['id']}"
        guess = json.dumps({"guess": ["red", "blue", "green", "yellow"]})
        code, result = self.request("POST", url + "/guesses", guess)
        self.assertEqual(code, 200)
        self.assertIn("feedback", result)
        code, game = self.request("GET", url)
        self.assertEqual((code, len(game["guesses"])), (200, 1))

    def test_play_a_duel(self):
        def player(name):
            code, made = self.request("POST", "/players", json.dumps({"name": name}))
            self.assertEqual(code, 201)
            return {"Authorization": "Bearer " + made["token"]}

        def post(headers, path, data=None):
            body = None if data is None else json.dumps(data)
            return self.request("POST", path, body, headers)

        host, joiner = player("Hana"), player("Jo")
        url = f"/duels/{post(host, '/duels')[1]['id']}"
        self.assertEqual(post(joiner, url + "/join")[0], 200)
        code_a, code_b = ["red"] * 4, ["blue"] * 4
        post(host, url + "/secret", {"secret": code_a})
        post(joiner, url + "/secret", {"secret": code_b})
        self.assertEqual(post(joiner, url + "/guesses", {"guess": code_a})[0], 200)
        code, result = post(host, url + "/guesses", {"guess": code_b})
        self.assertEqual((code, result["status"]), (200, "finished"))
        code, duel = self.request("GET", url, headers=host)
        self.assertEqual((code, duel["draw"]), (200, True))

    def test_no_token(self):
        code, result = self.request("GET", "/lobby")
        self.assertEqual(code, 401)
        self.assertIn("error", result)

    def test_bad_content_length(self):
        for length in ("abc", "-1", "4097", "9" * 5000):
            with self.subTest(length=length[:10]):
                code, result = self.request(
                    "POST", "/games", headers={"Content-Length": length})
                self.assertEqual(code, 400)
                self.assertIn("error", result)

    def test_unsupported_method(self):
        code, result = self.request("BREW", "/games")
        self.assertEqual(code, 501)
        self.assertIn("error", result)
        self.assertEqual(self.request("HEAD", "/health"), (501, None))


if __name__ == "__main__":
    unittest.main()
