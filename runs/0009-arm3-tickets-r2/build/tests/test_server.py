import json
import threading
import unittest
from http.client import HTTPConnection

from codeduel.app import App
from codeduel.server import create_server


class ServerTest(unittest.TestCase):
    def setUp(self):
        self.server = create_server(0, App())
        thread = threading.Thread(target=self.server.serve_forever)
        thread.start()
        self.addCleanup(thread.join)
        self.addCleanup(self.server.server_close)
        self.addCleanup(self.server.shutdown)

    def request(self, method, path, body=None, headers={}):
        connection = HTTPConnection(*self.server.server_address, timeout=5)
        self.addCleanup(connection.close)
        connection.request(method, path, body, headers)
        response = connection.getresponse()
        data = response.read()
        self.assertEqual(response.getheader("Content-Type"), "application/json")
        self.assertEqual(response.getheader("Content-Length"), str(len(data)))
        return response.status, json.loads(data)

    def test_play(self):
        self.assertEqual(self.request("GET", "/health")[0], 200)
        status, state = self.request("POST", "/games")
        self.assertEqual(status, 201)
        path = f"/games/{state['id']}"
        body = json.dumps({"guess": ["red", "blue", "green", "yellow"]})
        self.assertEqual(self.request("POST", path + "/guesses", body)[0], 200)
        status, state = self.request("GET", path)
        self.assertEqual((status, len(state["guesses"])), (200, 1))

    def test_duel(self):
        def post(path, payload, headers={}):
            return self.request("POST", path, json.dumps(payload), headers)

        auth = []
        for name in ("Ana", "Ben"):
            status, player = post("/players", {"name": name})
            self.assertEqual(status, 201)
            auth.append({"Authorization": f"Bearer {player['token']}"})
        host, joiner = auth
        status, state = post("/duels", {}, host)
        self.assertEqual(status, 201)
        path = f"/duels/{state['id']}"
        self.assertEqual(post(path + "/join", {}, joiner)[0], 200)
        code = ["red", "blue", "green", "yellow"]
        for headers in auth:
            self.assertEqual(post(path + "/secret", {"secret": code}, headers)[0], 200)
        miss = ["orange"] * 4
        self.assertEqual(post(path + "/guesses", {"guess": code}, joiner)[0], 200)
        status, result = post(path + "/guesses", {"guess": miss}, host)
        self.assertEqual((status, result["status"]), (200, "finished"))
        status, state = self.request("GET", path, headers=host)
        self.assertEqual((status, state["winner"]),
                         (200, state["players"][1]["playerId"]))
        self.assertEqual(len(state["secrets"]), 2)

    def test_errors_are_json(self):
        path = f"/games/{self.request('POST', '/games')[1]['id']}/guesses"
        self.assertEqual(self.request("POST", path, "nope")[0], 400)
        self.assertEqual(self.request("PUT", path)[0], 501)
        for headers in ({"Content-Length": "10001"}, {"Content-Length": "9" * 5000},
                        {"Content-Length": "-1"}, {"Transfer-Encoding": "chunked"}):
            with self.subTest(headers=str(headers)[:50]):
                status, payload = self.request("POST", path, headers=headers)
                self.assertEqual(status, 400)
                self.assertEqual(list(payload), ["error"])


if __name__ == "__main__":
    unittest.main()
