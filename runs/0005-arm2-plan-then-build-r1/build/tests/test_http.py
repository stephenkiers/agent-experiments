import http.client
import json
import threading
import unittest

from codeduel.api import Api
from codeduel.server import Server
from codeduel.store import GameStore

SECRET = ["red", "blue", "green", "yellow"]


class HttpTest(unittest.TestCase):
    def setUp(self):
        self.server = Server(("127.0.0.1", 0), Api(GameStore(lambda: tuple(SECRET))))
        self.server.RequestHandlerClass.log_message = lambda *args: None
        threading.Thread(target=self.server.serve_forever, daemon=True).start()
        self.addCleanup(self.server.server_close)
        self.addCleanup(self.server.shutdown)

    def request(self, method, path, body=None, headers={}):
        conn = http.client.HTTPConnection("127.0.0.1", self.server.server_port, timeout=5)
        self.addCleanup(conn.close)
        conn.request(method, path, body, headers)
        response = conn.getresponse()
        self.assertEqual(response.getheader("Content-Type"), "application/json")
        return response.status, json.loads(response.read())

    def test_full_game(self):
        status, game = self.request("POST", "/games")
        self.assertEqual(status, 201)
        path = f"/games/{game['id']}"
        status, reply = self.request("POST", path + "/guesses", json.dumps({"guess": SECRET}))
        self.assertEqual((status, reply["status"], reply["secret"]), (200, "won", SECRET))
        self.assertEqual(self.request("GET", path)[1]["status"], "won")

    def test_unsupported_methods_get_json(self):
        self.assertEqual(self.request("PUT", "/games")[0], 404)
        status, reply = self.request("BREW", "/games")
        self.assertEqual(status, 501)
        self.assertIn("error", reply)

    def test_bad_content_length(self):
        for headers in ({"Content-Length": "abc"}, {"Content-Length": "-1"},
                        {"Content-Length": "65537"}, {"Transfer-Encoding": "chunked"}):
            with self.subTest(headers=headers):
                self.assertEqual(self.request("POST", "/games", headers=headers)[0], 400)
