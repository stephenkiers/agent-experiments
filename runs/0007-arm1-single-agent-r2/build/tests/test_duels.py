import json
import threading
import unittest
from http.client import HTTPConnection

from codeduel.server import Handler, create_server

HOST_SECRET = ["red", "red", "blue", "green"]
JOINER_SECRET = ["yellow", "orange", "purple", "red"]
WRONG = ["purple"] * 4


class DuelTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        Handler.log_message = lambda *args: None
        cls.server = create_server("127.0.0.1", 0)
        threading.Thread(target=cls.server.serve_forever, daemon=True).start()

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()

    def call(self, method, path, player=None, body=None):
        headers = {"Authorization": f"Bearer {player['token']}"} if player else {}
        connection = HTTPConnection("127.0.0.1", self.server.server_address[1], timeout=5)
        try:
            connection.request(method, path, None if body is None else json.dumps(body), headers)
            response = connection.getresponse()
            return response.status, json.loads(response.read())
        finally:
            connection.close()

    def player(self, name="Sam"):
        status, player = self.call("POST", "/players", body={"name": name})
        self.assertEqual(status, 201)
        return player

    def open_duel(self):
        host, joiner = self.player("Ada"), self.player("Bo")
        status, duel = self.call("POST", "/duels", host)
        self.assertEqual((status, duel["status"]), (201, "waiting"))
        return f"/duels/{duel['id']}", host, joiner

    def started_duel(self):
        url, host, joiner = self.open_duel()
        self.assertEqual(self.call("POST", url + "/join", joiner)[1]["status"], "setup")
        self.call("POST", url + "/secret", host, {"secret": HOST_SECRET})
        state = self.call("POST", url + "/secret", joiner, {"secret": JOINER_SECRET})[1]
        self.assertEqual((state["status"], state["turn"]), ("in_progress", joiner["playerId"]))
        return url, host, joiner

    def guess(self, url, player, guess):
        status, reply = self.call("POST", url + "/guesses", player, {"guess": guess})
        self.assertEqual(status, 200, reply)
        self.assertEqual(set(reply), {"feedback", "status", "turn", "guessesLeft"})
        return reply

    def finish(self, joiner_guess, host_guess):
        url, host, joiner = self.started_duel()
        self.guess(url, joiner, joiner_guess)
        self.guess(url, host, host_guess)
        return self.call("GET", url, host)[1], url, host, joiner

    def test_names(self):
        self.assertEqual(self.player("  Ada ")["name"], "Ada")
        self.player("x" * 20)
        for body in (None, {}, {"name": ""}, {"name": "   "}, {"name": "x" * 21},
                     {"name": 5}, {"name": "a\nb"}, {"name": "\ud800"}):
            with self.subTest(body=body):
                self.assertEqual(self.call("POST", "/players", body=body)[0], 400)

    def test_token_is_needed(self):
        for method, path in (("POST", "/duels"), ("GET", "/lobby"), ("GET", "/duels/x"),
                             ("POST", "/duels/x/join"), ("POST", "/duels/x/secret"),
                             ("POST", "/duels/x/guesses")):
            for player in (None, {"token": "nope"}):
                with self.subTest(path=path, player=player):
                    self.assertEqual(self.call(method, path, player)[0], 401)

    def test_unknown_duel_and_outsiders(self):
        url, host, joiner = self.started_duel()
        outsider = self.player()
        for method, action in (("GET", ""), ("POST", "/secret"), ("POST", "/guesses")):
            self.assertEqual(self.call(method, url + action, outsider)[0], 403)
            self.assertEqual(self.call(method, "/duels/nope" + action, host)[0], 404)
        self.assertEqual(self.call("POST", url + "/join", outsider)[0], 409)
        self.assertEqual(self.call("POST", "/duels/nope/join", host)[0], 404)

    def test_lobby_and_setup(self):
        url, host, joiner = self.open_duel()
        duel_id = url.rsplit("/", 1)[1]

        def listed():
            return [d for d in self.call("GET", "/lobby", joiner)[1]["duels"] if d["id"] == duel_id]

        self.assertEqual(listed(), [{"id": duel_id, "host": {
            "playerId": host["playerId"], "name": "Ada"}}])
        secret = {"secret": HOST_SECRET}
        self.assertEqual(self.call("POST", url + "/secret", host, secret)[0], 409)
        self.assertEqual(self.call("POST", url + "/join", host)[0], 409)
        self.call("POST", url + "/join", joiner)
        self.assertEqual(listed(), [])
        self.assertEqual(self.call("POST", url + "/guesses", joiner, {"guess": WRONG})[0], 409)
        self.assertEqual(self.call("POST", url + "/secret", host, {"secret": ["pink"]})[0], 400)
        state = self.call("POST", url + "/secret", host, secret)[1]
        self.assertEqual([p["secretSet"] for p in state["players"]], [True, False])
        self.assertNotIn("secrets", state)
        self.assertNotIn("blue", json.dumps(state))
        self.assertEqual(self.call("POST", url + "/secret", host, secret)[0], 409)

    def test_turns(self):
        url, host, joiner = self.started_duel()
        self.assertEqual(self.call("POST", url + "/guesses", host, {"guess": WRONG})[0], 409)
        self.assertEqual(self.call("POST", url + "/guesses", joiner, {"guess": []})[0], 400)
        reply = self.guess(url, joiner, WRONG)
        self.assertEqual((reply["turn"], reply["guessesLeft"]), (host["playerId"], 7))

    def test_host_gets_a_last_turn_and_loses(self):
        url, host, joiner = self.started_duel()
        reply = self.guess(url, joiner, HOST_SECRET)
        self.assertEqual((reply["status"], reply["turn"]), ("in_progress", host["playerId"]))
        state = self.call("GET", url, host)[1]
        self.assertEqual((state["winner"], state["draw"]), (None, False))
        self.assertNotIn("secrets", state)
        reply = self.guess(url, host, WRONG)
        self.assertEqual((reply["status"], reply["turn"]), ("finished", None))
        state = self.call("GET", url, host)[1]
        self.assertEqual((state["winner"], state["draw"]), (joiner["playerId"], False))
        self.assertEqual(state["secrets"], {host["playerId"]: HOST_SECRET,
                                            joiner["playerId"]: JOINER_SECRET})
        self.assertEqual(self.call("POST", url + "/guesses", joiner, {"guess": WRONG})[0], 409)

    def test_host_wins(self):
        state, _, host, _ = self.finish(WRONG, JOINER_SECRET)
        self.assertEqual((state["status"], state["winner"], state["draw"]),
                         ("finished", host["playerId"], False))

    def test_both_crack_in_one_round(self):
        state = self.finish(HOST_SECRET, JOINER_SECRET)[0]
        self.assertEqual((state["status"], state["winner"], state["draw"]),
                         ("finished", None, True))

    def test_draw_after_eight_each(self):
        url, host, joiner = self.started_duel()
        for _ in range(8):
            self.guess(url, joiner, WRONG)
            reply = self.guess(url, host, ["green"] * 4)
        self.assertEqual((reply["status"], reply["guessesLeft"]), ("finished", 0))
        state = self.call("GET", url, joiner)[1]
        self.assertEqual((state["winner"], state["draw"]), (None, True))
