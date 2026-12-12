import json
import tempfile
import threading
import unittest
from concurrent.futures import ThreadPoolExecutor
from http.client import HTTPConnection

from codeduel.server import Handler, create_server

HOST_SECRET = ["red", "red", "blue", "green"]
JOINER_SECRET = ["yellow", "orange", "purple", "red"]
WRONG = ["blue"] * 4


class DuelTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        Handler.log_message = lambda *args: None
        data = tempfile.TemporaryDirectory()
        cls.addClassCleanup(data.cleanup)
        cls.server = create_server("127.0.0.1", 0, data.name)
        threading.Thread(target=cls.server.serve_forever, daemon=True).start()

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()

    def request(self, method, path, player=None, body=None, header=None):
        connection = HTTPConnection("127.0.0.1", self.server.server_port, timeout=5)
        headers = {}
        if player:
            headers["Authorization"] = "Bearer " + player["token"]
        if header is not None:
            headers["Authorization"] = header
        try:
            connection.request(
                method, path, None if body is None else json.dumps(body), headers)
            response = connection.getresponse()
            return response.status, json.loads(response.read())
        finally:
            connection.close()

    def player(self, name="Sam"):
        status, player = self.request("POST", "/players", body={"name": name})
        self.assertEqual(status, 201)
        return player

    def open_duel(self):
        host = self.player("Host")
        status, duel = self.request("POST", "/duels", host)
        self.assertEqual((status, duel["status"]), (201, "waiting"))
        return host, "/duels/" + duel["id"]

    def set_secret(self, duel, player, secret):
        return self.request("POST", duel + "/secret", player, {"secret": secret})

    def test_private_duels(self):
        host, friend, other = self.player(), self.player(), self.player()
        create = lambda body: self.request("POST", "/duels", host, body)
        join = lambda player, code: self.request(
            "POST", "/duels/join-by-code", player, {"code": code})
        status, duel = create({"private": True, "difficulty": "hard"})
        self.assertEqual((status, duel["private"], duel["difficulty"]),
                         (201, True, "hard"))
        self.assertRegex(duel["code"], r"\A[A-Z0-9]{6}\Z")
        self.assertNotEqual(create({"private": True})[1]["code"], duel["code"])
        public = create({})[1]
        self.assertEqual((public["private"], public["code"]), (False, None))
        self.assertEqual(create({"private": "yes"})[0], 400)
        lobby = self.request("GET", "/lobby", other)[1]["duels"]
        self.assertNotIn(duel["id"], [entry["id"] for entry in lobby])
        path = "/duels/" + duel["id"]
        self.assertEqual(self.request("POST", path + "/join", friend)[0], 403)
        self.assertEqual(join(None, duel["code"])[0], 401)
        for code in (None, 5, "", "nope"):
            self.assertEqual(join(friend, code)[0], 404)
        self.assertEqual(join(host, duel["code"])[0], 409)
        status, joined = join(friend, duel["code"].lower())
        self.assertEqual((status, joined["status"]), (200, "setup"))
        self.assertEqual(join(other, duel["code"])[0], 409)
        self.request("POST", path + "/forfeit", friend)
        status, rematch = self.request("POST", path + "/rematch", host)
        self.assertEqual((status, rematch["private"]), (201, True))
        self.assertNotEqual(rematch["code"], duel["code"])

    def test_stats(self):
        ada, bob = self.player("Ada"), self.player("Bob")

        def stats(of, viewer=ada):
            return self.request("GET", f"/players/{of['playerId']}/stats", viewer)

        def record(of, won, lost, drawn):
            return 200, {"playerId": of["playerId"], "name": of["name"],
                         "played": won + lost + drawn,
                         "won": won, "lost": lost, "drawn": drawn}

        def duel():
            path = "/duels/" + self.request("POST", "/duels", ada)[1]["id"]
            self.request("POST", path + "/join", bob)
            return path

        duel()  # unfinished, so not counted
        self.assertEqual(stats(ada), record(ada, 0, 0, 0))
        self.request("POST", duel() + "/forfeit", bob)
        drawn = duel()
        self.set_secret(drawn, ada, HOST_SECRET)
        self.set_secret(drawn, bob, JOINER_SECRET)
        self.request("POST", drawn + "/guesses", bob, {"guess": HOST_SECRET})
        self.request("POST", drawn + "/guesses", ada, {"guess": JOINER_SECRET})
        self.assertEqual(stats(ada), record(ada, 1, 0, 1))
        self.assertEqual(stats(bob), record(bob, 0, 1, 1))
        self.assertEqual(stats(bob, viewer=self.player()), record(bob, 0, 1, 1))
        self.assertEqual(stats({"playerId": "nobody"})[0], 404)
        self.assertEqual(stats(ada, viewer=None)[0], 401)

    def test_leaderboard(self):
        def account(name):
            body = {"username": name, "password": "pass"}
            return self.request("POST", "/accounts", body=body)[1]

        def beat(winner, loser):
            path = "/duels/" + self.request("POST", "/duels", winner)[1]["id"]
            self.request("POST", path + "/join", loser)
            self.request("POST", path + "/forfeit", loser)

        def leaders():
            status, result = self.request("GET", "/leaderboard")
            self.assertEqual(status, 200)
            return result["leaders"]

        # Other tests share the server, but none of them uses accounts.
        self.assertEqual(leaders(), [])
        guest = self.player("Guest")
        top, zed, amy, bea = map(account, ("top", "Zed", "amy", "Bea"))
        account("idle")
        for winner, loser in ((top, guest), (top, guest), (zed, guest),
                              (amy, guest), (bea, guest), (guest, bea),
                              (guest, top), (guest, top)):
            beat(winner, loser)
        self.assertEqual(
            [(e["name"], e["won"], e["lost"], e["drawn"]) for e in leaders()],
            [("top", 2, 2, 0), ("amy", 1, 0, 0), ("Zed", 1, 0, 0),
             ("Bea", 1, 1, 0)])
        self.assertEqual(leaders()[0]["playerId"], top["playerId"])
        for number in range(8):
            beat(account(f"extra{number}"), guest)
        self.assertEqual(len(leaders()), 10)

    def test_forfeit(self):
        for secrets_set in (0, 1, 2):
            with self.subTest(secrets_set=secrets_set):
                host, duel = self.open_duel()
                joiner = self.player()
                forfeit = duel + "/forfeit"
                self.assertEqual(self.request("POST", forfeit, host)[0], 409)
                self.request("POST", duel + "/join", joiner)
                for player in (host, joiner)[:secrets_set]:
                    self.set_secret(duel, player, HOST_SECRET)
                self.assertEqual(self.request("POST", forfeit)[0], 401)
                self.assertEqual(self.request("POST", forfeit, self.player())[0], 403)
                # The joiner has the first turn, so the host gives up out of turn.
                status, state = self.request("POST", forfeit, host)
                self.assertEqual(status, 200)
                self.assertEqual(
                    (state["status"], state["winner"], state["forfeitedBy"],
                     state["draw"], state["turn"], len(state["secrets"])),
                    ("finished", joiner["playerId"], host["playerId"],
                     False, None, secrets_set))
                self.assertEqual(self.request("GET", duel, joiner), (200, state))
                self.assertEqual(self.request("POST", forfeit, joiner)[0], 409)
                self.assertEqual(self.set_secret(duel, joiner, HOST_SECRET)[0], 409)
                self.assertEqual(self.guess(duel, joiner, WRONG)[0], 409)
        self.assertEqual(
            self.request("POST", "/duels/nope/forfeit", self.player())[0], 404)

    def test_rematch(self):
        host, duel = self.open_duel()
        joiner = self.player()
        rematch = duel + "/rematch"
        self.assertEqual(self.request("POST", rematch, host)[0], 409)
        self.request("POST", duel + "/join", joiner)
        self.assertEqual(self.request("POST", rematch, host)[0], 409)
        self.request("POST", duel + "/forfeit", host)
        self.assertEqual(self.request("POST", rematch)[0], 401)
        self.assertEqual(self.request("POST", rematch, self.player())[0], 403)
        status, new = self.request("POST", rematch, host)
        self.assertEqual(
            (status, new["status"], new["rematchId"],
             [p["playerId"] for p in new["players"]]),
            (201, "setup", None, [joiner["playerId"], host["playerId"]]))
        self.assertEqual(self.request("POST", rematch, joiner), (200, new))
        self.assertEqual(
            self.request("GET", duel, host)[1]["rematchId"], new["id"])
        lobby = self.request("GET", "/lobby", host)[1]["duels"]
        self.assertNotIn(new["id"], [entry["id"] for entry in lobby])
        self.request("POST", f"/duels/{new['id']}/forfeit", host)
        self.assertEqual(
            self.request("POST", f"/duels/{new['id']}/rematch", host)[0], 201)
        self.assertEqual(
            self.request("POST", "/duels/nope/rematch", host)[0], 404)

    def guess(self, duel, player, colours):
        return self.request("POST", duel + "/guesses", player, {"guess": colours})

    def started_duel(self):
        host, duel = self.open_duel()
        joiner = self.player("Joiner")
        self.assertEqual(self.request("POST", duel + "/join", joiner)[0], 200)
        self.set_secret(duel, host, HOST_SECRET)
        state = self.set_secret(duel, joiner, JOINER_SECRET)[1]
        self.assertEqual((state["status"], state["turn"]),
                         ("in_progress", joiner["playerId"]))
        return host, joiner, duel

    def play_round(self, duel, host, joiner, joiner_guess, host_guess):
        status, first = self.guess(duel, joiner, joiner_guess)
        self.assertEqual((status, first["status"], first["turn"]),
                         (200, "in_progress", host["playerId"]))
        status, second = self.guess(duel, host, host_guess)
        self.assertEqual(status, 200)
        return second

    def check_result(self, duel, player, winner):
        state = self.request("GET", duel, player)[1]
        self.assertEqual(state["status"], "finished")
        self.assertIsNone(state["turn"])
        self.assertEqual(state["winner"], winner and winner["playerId"])
        self.assertEqual(state["draw"], winner is None)
        self.assertEqual(list(state["secrets"].values()),
                         [HOST_SECRET, JOINER_SECRET])

    def test_names(self):
        self.assertEqual(self.player("  Zoë 🦊 ")["name"], "Zoë 🦊")
        self.assertEqual(self.player("x" * 20)["name"], "x" * 20)
        for name in (None, 5, "", "   ", "x" * 21, "a\nb", "​", "\ud800"):
            with self.subTest(name=name):
                status = self.request("POST", "/players", body={"name": name})[0]
                self.assertEqual(status, 400)

    def test_token_is_required(self):
        host, duel = self.open_duel()
        for method, path in (
                ("POST", "/duels"), ("GET", "/lobby"), ("GET", duel),
                ("POST", duel + "/join"), ("POST", duel + "/secret"),
                ("POST", duel + "/guesses"), ("GET", "/duels/nope")):
            for header in (None, "Bearer nope", "Bearer", host["token"]):
                with self.subTest(path=path, header=header):
                    self.assertEqual(
                        self.request(method, path, header=header)[0], 401)

    def test_unknown_duel_and_outsiders(self):
        host, joiner, duel = self.started_duel()
        outsider = self.player()
        for method, suffix in (("GET", ""), ("POST", "/secret"),
                               ("POST", "/guesses")):
            self.assertEqual(
                self.request(method, duel + suffix, outsider)[0], 403)
            self.assertEqual(
                self.request(method, "/duels/nope" + suffix, host)[0], 404)
        self.assertEqual(self.request("POST", "/duels/nope/join", host)[0], 404)
        self.assertEqual(self.request("POST", duel + "/join", outsider)[0], 409)

    def test_lobby_and_setup(self):
        host, duel = self.open_duel()
        duel_id = duel.rsplit("/", 1)[1]

        def listed():
            duels = self.request("GET", "/lobby", host)[1]["duels"]
            return [d for d in duels if d["id"] == duel_id]

        self.assertEqual(listed(), [{"id": duel_id, "host": {
            "playerId": host["playerId"], "name": "Host"},
            "difficulty": "normal"}])
        self.assertEqual(self.request("POST", duel + "/join", host)[0], 409)
        self.assertEqual(self.set_secret(duel, host, HOST_SECRET)[0], 409)
        joiner = self.player()
        state = self.request("POST", duel + "/join", joiner)[1]
        self.assertEqual(state["status"], "setup")
        self.assertEqual(listed(), [])
        self.assertEqual(self.guess(duel, joiner, WRONG)[0], 409)
        self.assertEqual(self.set_secret(duel, host, ["red"])[0], 400)
        state = self.set_secret(duel, host, HOST_SECRET)[1]
        self.assertEqual([p["secretSet"] for p in state["players"]], [True, False])
        self.assertNotIn("secrets", state)
        self.assertNotIn(json.dumps(HOST_SECRET), json.dumps(state))
        self.assertEqual(self.set_secret(duel, host, WRONG)[0], 409)

    def test_turns_and_invalid_guess(self):
        host, joiner, duel = self.started_duel()
        self.assertEqual(self.guess(duel, host, WRONG)[0], 409)
        self.assertEqual(self.guess(duel, joiner, ["pink"] * 4)[0], 400)
        result = self.guess(duel, joiner, WRONG)[1]
        self.assertEqual(result, {
            "feedback": {"exact": 1, "partial": 0}, "status": "in_progress",
            "turn": host["playerId"], "guessesLeft": 7})
        self.assertNotIn("secrets", self.request("GET", duel, host)[1])

    def test_joiner_wins_after_host_has_replied(self):
        host, joiner, duel = self.started_duel()
        result = self.play_round(duel, host, joiner, HOST_SECRET, WRONG)
        self.assertEqual((result["status"], result["turn"]), ("finished", None))
        self.check_result(duel, host, joiner)
        self.assertEqual(self.guess(duel, joiner, WRONG)[0], 409)

    def test_host_wins(self):
        host, joiner, duel = self.started_duel()
        self.play_round(duel, host, joiner, WRONG, JOINER_SECRET)
        self.check_result(duel, joiner, host)

    def test_both_crack_in_the_same_round(self):
        host, joiner, duel = self.started_duel()
        self.play_round(duel, host, joiner, HOST_SECRET, JOINER_SECRET)
        self.check_result(duel, host, None)

    def test_draw_when_guesses_run_out(self):
        host, joiner, duel = self.started_duel()
        for _ in range(8):
            result = self.play_round(duel, host, joiner, WRONG, WRONG)
        self.assertEqual((result["status"], result["guessesLeft"]),
                         ("finished", 0))
        self.check_result(duel, host, None)

    def test_only_one_child_can_join(self):
        _, duel = self.open_duel()
        players = [self.player() for _ in range(10)]
        with ThreadPoolExecutor(10) as pool:
            statuses = list(pool.map(
                lambda p: self.request("POST", duel + "/join", p)[0], players))
        self.assertEqual(sorted(statuses), [200] + [409] * 9)


if __name__ == "__main__":
    unittest.main()
