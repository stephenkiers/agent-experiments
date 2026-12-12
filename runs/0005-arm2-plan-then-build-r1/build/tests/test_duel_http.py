import http.client
import json
import threading
import unittest
from concurrent.futures import ThreadPoolExecutor

from codeduel.api import Api
from codeduel.server import Server
from codeduel.store import GameStore


class DuelHttpTest(unittest.TestCase):
    def setUp(self):
        self.server = Server(("127.0.0.1", 0), Api(GameStore()))
        self.server.RequestHandlerClass.log_message = lambda *args: None
        threading.Thread(target=self.server.serve_forever, daemon=True).start()
        self.addCleanup(self.server.server_close)
        self.addCleanup(self.server.shutdown)

    def request(self, method, path, body=None, token=None):
        conn = http.client.HTTPConnection("127.0.0.1", self.server.server_port, timeout=10)
        try:
            headers = {"Authorization": f"Bearer {token}"} if token else {}
            conn.request(method, path, json.dumps(body) if body else None, headers)
            response = conn.getresponse()
            return response.status, json.loads(response.read())
        finally:
            conn.close()

    def play(self, number):
        host, joiner = (self.request("POST", "/players", {"name": f"p{number}"})[1]["token"]
                        for _ in range(2))
        path = "/duels/" + self.request("POST", "/duels", token=host)[1]["id"]
        self.request("POST", path + "/join", token=joiner)
        code = ["red", "blue", "green", "yellow"]
        for token in (host, joiner):
            self.request("POST", path + "/secret", {"secret": code}, token)
        for token in (joiner, host):
            self.request("POST", path + "/guesses", {"guess": code}, token)
        return self.request("GET", path, token=host)

    def test_full_duel(self):
        status, state = self.play(0)
        self.assertEqual((status, state["status"], state["draw"]), (200, "finished", True))
        self.assertEqual(self.request("GET", "/duels/" + state["id"])[0], 401)

    def test_many_duels_at_once(self):
        with ThreadPoolExecutor(8) as pool:
            results = list(pool.map(self.play, range(24)))
        self.assertEqual({s["status"] for _, s in results}, {"finished"})
        self.assertEqual(len({s["id"] for _, s in results}), 24)
        for _, state in results:
            self.assertEqual(len({p["name"] for p in state["players"]}), 1)
            self.assertEqual([len(p["guesses"]) for p in state["players"]], [1, 1])
