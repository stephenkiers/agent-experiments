import json
import threading
import unittest
from http.client import HTTPConnection

from codeduel.duel import Duel
from codeduel.game import HARD, NORMAL, Game, random_code
from codeduel.server import Handler, create_server

CODE = ["pink", "white", "red", "red", "blue"]


class HardModeTest(unittest.TestCase):
    def setUp(self):
        Handler.log_message = lambda *args: None
        self.server = create_server("127.0.0.1", 0, make_secret=lambda rules: CODE)
        threading.Thread(target=self.server.serve_forever, daemon=True).start()
        self.addCleanup(self.server.server_close)
        self.addCleanup(self.server.shutdown)

    def call(self, method, path, player=None, body=None):
        connection = HTTPConnection(*self.server.server_address, timeout=5)
        headers = {"Authorization": f"Bearer {player['token']}"} if player else {}
        connection.request(method, path, None if body is None else json.dumps(body), headers)
        response = connection.getresponse()
        result = response.status, json.loads(response.read())
        connection.close()
        return result

    def test_hard_game(self):
        game = self.call("POST", "/games", body={"difficulty": "hard"})[1]
        self.assertEqual((game["difficulty"], game["maxGuesses"]), ("hard", 10))
        url = f"/games/{game['id']}/guesses"
        self.assertEqual(self.call("POST", url, body={"guess": CODE[:4]})[0], 400)
        for _ in range(9):
            result = self.call("POST", url, body={"guess": ["green"] * 5})[1]
        self.assertEqual(result["status"], "in_progress")
        result = self.call("POST", url, body={"guess": [c.upper() for c in CODE]})[1]
        self.assertEqual((result["status"], result["secret"]), ("won", CODE))

    def test_bad_difficulty(self):
        player = self.call("POST", "/players", body={"name": "Ann"})[1]
        for value in ("easy", "HARD", "", None, 1, [], {}):
            for path in ("/games", "/duels"):
                with self.subTest(path=path, value=value):
                    body = {"difficulty": value}
                    self.assertEqual(self.call("POST", path, player, body)[0], 400)
        self.assertEqual(self.call("GET", "/lobby", player)[1], {"duels": []})

    def test_hard_duel(self):
        ann = self.call("POST", "/players", body={"name": "Ann"})[1]
        ben = self.call("POST", "/players", body={"name": "Ben"})[1]
        duel = self.call("POST", "/duels", ann, {"difficulty": "hard"})[1]
        self.assertEqual((duel["difficulty"], duel["maxGuesses"]), ("hard", 10))
        self.assertEqual(self.call("GET", "/lobby", ben)[1]["duels"][0]["difficulty"], "hard")
        url = f"/duels/{duel['id']}"
        self.call("POST", url + "/join", ben)
        self.assertEqual(self.call("POST", url + "/secret", ann, {"secret": CODE[:4]})[0], 400)
        for player in (ann, ben):
            self.assertEqual(self.call("POST", url + "/secret", player, {"secret": CODE})[0], 200)
        for turn in range(10):
            for player in (ben, ann):
                status, result = self.call("POST", url + "/guesses", player, {"guess": ["green"] * 5})
                self.assertEqual((status, result["guessesLeft"]), (200, 9 - turn))
        state = self.call("GET", url, ann)[1]
        self.assertEqual((state["status"], state["draw"]), ("finished", True))


class SavedRulesTest(unittest.TestCase):
    def test_difficulty_survives_saving(self):
        self.assertEqual(Game.from_data(Game(CODE, HARD).to_data()).rules, HARD)
        self.assertEqual(Duel.from_data(Duel("a", HARD).to_data()).rules, HARD)

    def test_data_saved_before_difficulties_is_normal(self):
        for made, kind in ((Game(CODE[:4]), Game), (Duel("a"), Duel)):
            data = made.to_data()
            del data["difficulty"]
            self.assertEqual(kind.from_data(data).rules, NORMAL)

    def test_secrets_fit_the_rules(self):
        for rules in (NORMAL, HARD):
            code = random_code(rules)
            self.assertEqual(len(code), rules.code_length)
            self.assertLessEqual(set(code), set(rules.colours))


if __name__ == "__main__":
    unittest.main()
