import json
import threading
import unittest
from http.client import HTTPConnection

from codeduel.games import GameStore
from codeduel.server import Server


class ServerTest(unittest.TestCase):
    def setUp(self):
        store = GameStore(new_secret=lambda: ["red", "blue", "green", "yellow"])
        self.server = Server(("127.0.0.1", 0), store)
        self.server.RequestHandlerClass.log_message = lambda *args: None
        threading.Thread(target=self.server.serve_forever, daemon=True).start()
        self.addCleanup(self.server.server_close)
        self.addCleanup(self.server.shutdown)

    def call(self, method, path, body=None, token=None):
        conn = HTTPConnection(*self.server.server_address, timeout=5)
        self.addCleanup(conn.close)
        headers = {"Authorization": f"Bearer {token}"} if token else {}
        conn.request(method, path, body, headers)
        response = conn.getresponse()
        return response.status, json.loads(response.read())

    def test_a_whole_game(self):
        self.assertEqual(self.call("GET", "/health")[0], 200)
        status, game = self.call("POST", "/games")
        self.assertEqual(status, 201)
        self.assertEqual(game, {"id": game["id"], "status": "in_progress",
                                "maxGuesses": 8, "guessesLeft": 8, "guesses": []})
        url = f"/games/{game['id']}"

        guess = json.dumps({"guess": ["RED", "green", "purple", "purple"]})
        self.assertEqual(self.call("POST", url + "/guesses", guess), (200, {
            "feedback": {"exact": 1, "partial": 1},
            "status": "in_progress", "guessesLeft": 7}))
        state = self.call("GET", url)[1]
        self.assertEqual(state["guesses"][0]["guess"], ["red", "green", "purple", "purple"])
        self.assertNotIn("secret", state)

        win = json.dumps({"guess": ["red", "blue", "green", "yellow"]})
        result = self.call("POST", url + "/guesses", win)[1]
        self.assertEqual((result["status"], result["secret"][0]), ("won", "red"))
        self.assertIn("secret", self.call("GET", url)[1])
        self.assertEqual(self.call("POST", url + "/guesses", win)[0], 409)

    def test_errors(self):
        url = f"/games/{self.call('POST', '/games', '{}')[1]['id']}"
        for body in (None, "{", "[]", '"x"', "{}", "[" * 5000, "x" * 20000):
            status, payload = self.call("POST", url + "/guesses", body)
            self.assertEqual((status, list(payload)), (400, ["error"]), str(body)[:20])
        self.assertEqual(self.call("GET", url)[1]["guessesLeft"], 8)
        self.assertEqual(self.call("GET", "/games/nope")[0], 404)
        self.assertEqual(self.call("POST", "/games/nope/guesses", "{}")[0], 404)
        self.assertEqual(self.call("GET", "/nothing")[0], 404)
        self.assertEqual(self.call("DELETE", url)[0], 501)

    def player(self, name):
        status, player = self.call("POST", "/players", json.dumps({"name": name}))
        self.assertEqual(status, 201)
        return player

    def test_a_whole_duel(self):
        ada, bo, cy = (self.player(name) for name in ("Ada", "Bo", "Cy"))
        a, b, c = ada["token"], bo["token"], cy["token"]
        status, duel = self.call("POST", "/duels", token=a)
        self.assertEqual((status, duel["status"]), (201, "waiting"))
        url = f"/duels/{duel['id']}"
        secret = json.dumps({"secret": ["Red", "red", "red", "red"]})
        guess = json.dumps({"guess": ["red", "red", "red", "red"]})

        self.assertEqual(self.call("GET", "/lobby", token=b), (200, {"duels": [
            {"id": duel["id"], "host": {"playerId": ada["playerId"], "name": "Ada"}}]}))
        self.assertEqual(self.call("POST", url + "/secret", secret, a)[0], 409)
        self.assertEqual(self.call("POST", url + "/join", token=a)[0], 409)
        self.assertEqual(self.call("POST", url + "/join", token=b)[1]["status"], "setup")
        self.assertEqual(self.call("POST", url + "/join", token=c)[0], 409)
        self.assertEqual(self.call("GET", "/lobby", token=c)[1], {"duels": []})
        self.assertEqual(self.call("GET", url, token=c)[0], 403)
        self.assertEqual(self.call("POST", url + "/guesses", guess, b)[0], 409)
        self.assertEqual(self.call("POST", url + "/secret", "{}", a)[0], 400)
        self.assertEqual(self.call("POST", url + "/secret", secret, a)[0], 200)
        self.assertEqual(self.call("POST", url + "/secret", secret, a)[0], 409)
        state = self.call("POST", url + "/secret", secret, b)[1]
        self.assertEqual((state["status"], state["turn"]), ("in_progress", bo["playerId"]))
        self.assertNotIn("red", json.dumps(state))
        self.assertEqual(self.call("POST", url + "/guesses", guess, a)[0], 409)
        self.assertEqual(self.call("POST", url + "/guesses", "{}", b)[0], 400)
        self.assertEqual(self.call("POST", url + "/guesses", guess, b), (200, {
            "feedback": {"exact": 4, "partial": 0}, "status": "in_progress",
            "turn": ada["playerId"], "guessesLeft": 7}))
        self.assertEqual(self.call("POST", url + "/guesses", guess, a)[1]["status"], "finished")
        state = self.call("GET", url, token=a)[1]
        self.assertEqual((state["draw"], len(state["secrets"])), (True, 2))

    def test_duel_errors(self):
        for body in ("{}", '{"name": ""}', '{"name": "  "}', '{"name": 7}',
                     json.dumps({"name": "x" * 21})):
            self.assertEqual(self.call("POST", "/players", body)[0], 400, body)
        for method, path in (("POST", "/duels"), ("GET", "/lobby"), ("GET", "/duels/nope"),
                             ("POST", "/duels/nope/join"), ("POST", "/duels/nope/secret"),
                             ("POST", "/duels/nope/guesses")):
            for token in (None, "wrong"):
                self.assertEqual(self.call(method, path, "{", token)[0], 401, path)
        token = self.player("Ada")["token"]
        self.assertEqual(self.call("GET", "/duels/nope", token=token)[0], 404)
        self.assertEqual(self.call("POST", "/duels/nope/join", token=token)[0], 404)


if __name__ == "__main__":
    unittest.main()
