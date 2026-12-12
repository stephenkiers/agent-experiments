"""Hard mode over real HTTP."""

from codeduel import rules
from tests import test_http
from tests.test_http import HARD_SECRET, SECRET

MISS = ["orange"] * 5


class HardModeTest(test_http.ServerTestCase):
    def player(self, name):
        return self.call("POST", "/players", {"name": name})[1]["token"]

    def test_bad_difficulty(self):
        token = self.player("Ada")
        for value in ("easy", "HARD", "", None, 1, [], {}):
            with self.subTest(value=value):
                body = {"difficulty": value}
                self.assertEqual(self.call("POST", "/games", body)[0], 400)
                self.assertEqual(self.call("POST", "/duels", body, token)[0], 400)

    def test_practice_game(self):
        game = self.call("POST", "/games", {"difficulty": "hard"})[1]
        self.assertEqual((game["difficulty"], game["maxGuesses"]), ("hard", 10))
        path = f"/games/{game['id']}/guesses"
        self.assertEqual(self.call("POST", path, {"guess": SECRET})[0], 400)
        for left in range(9, -1, -1):
            result = self.call("POST", path, {"guess": MISS})[1]
            self.assertEqual(result["guessesLeft"], left)
        self.assertEqual((result["status"], result["secret"]), ("lost", HARD_SECRET))

    def test_normal_rejects_new_colours(self):
        game = self.call("POST", "/games", {"difficulty": "normal"})[1]
        path = f"/games/{game['id']}/guesses"
        for guess in (["pink"] * 4, ["white"] * 4, HARD_SECRET):
            self.assertEqual(self.call("POST", path, {"guess": guess})[0], 400)

    def test_duel_survives_restart_and_draws_after_ten_each(self):
        host, joiner = self.player("Ada"), self.player("Bo")
        duel = self.call("POST", "/duels", {"difficulty": "hard"}, host)[1]
        lobby = self.call("GET", "/lobby", token=host)[1]["duels"]
        self.assertEqual(lobby[0]["difficulty"], "hard")
        path = "/duels/" + duel["id"]
        self.call("POST", path + "/join", token=joiner)
        for token in (host, joiner):
            short = self.call("POST", path + "/secret", {"secret": SECRET}, token)
            self.assertEqual(short[0], 400)
            self.call("POST", path + "/secret", {"secret": HARD_SECRET}, token)
        self.stop_server()
        self.start_server()
        for _ in range(10):
            for token in (joiner, host):
                status = self.call("POST", path + "/guesses", {"guess": MISS}, token)[0]
                self.assertEqual(status, 200)
        state = self.call("GET", path, token=host)[1]
        self.assertEqual(
            (state["status"], state["draw"], state["difficulty"], state["maxGuesses"]),
            ("finished", True, rules.HARD.name, 10),
        )
