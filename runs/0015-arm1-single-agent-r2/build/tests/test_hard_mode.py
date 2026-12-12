"""Hard mode, and data saved before there were difficulties."""

import tempfile
import unittest

from codeduel import rules
from codeduel.duel import DuelStore
from codeduel.game import GameStore
from codeduel.players import PlayerStore
from codeduel.storage import Database

from .test_saved_data import SECRET, SavedDataTest

HARD_SECRET = ["pink", "white", "red", "blue", "green"]


class HardModeTest(SavedDataTest):
    # Only borrow the server helpers, not the tests.
    test_accounts = test_nothing_plain_is_saved = None
    test_duels_and_games_survive_every_step = None

    def test_hard_duel_and_game(self):
        host = self.ok("POST", "/players", {"name": "A"})["token"]
        joiner = self.ok("POST", "/players", {"name": "B"})["token"]
        duel = self.ok("POST", "/duels", {"difficulty": "hard"}, host)
        self.assertEqual((duel["difficulty"], duel["maxGuesses"]), ("hard", 10))
        lobby = self.ok("GET", "/lobby", token=host)["duels"]
        self.assertEqual(lobby[0]["difficulty"], "hard")
        path = "/duels/" + duel["id"]
        self.ok("POST", path + "/join", token=joiner)
        for token in (host, joiner):
            self.assertEqual(self.request(
                "POST", path + "/secret", {"secret": SECRET}, token)[0], 400)
            self.ok("POST", path + "/secret", {"secret": HARD_SECRET}, token)
        game = self.ok("POST", "/games", {"difficulty": "hard"})
        self.assertEqual((game["difficulty"], game["guessesLeft"]), ("hard", 10))
        self.restart()
        for turn in range(10):
            for token in (joiner, host):
                result = self.ok("POST", path + "/guesses",
                                 {"guess": ["white"] * 5}, token)
                self.assertEqual(result["guessesLeft"], 9 - turn)
        state = self.ok("GET", path, token=host)
        self.assertEqual((state["status"], state["draw"]), ("finished", True))
        result = self.ok("POST", f"/games/{game['id']}/guesses",
                         {"guess": ["Pink"] * 5})
        self.assertEqual(result["guessesLeft"], 9)

    def test_difficulty_is_checked(self):
        token = self.ok("POST", "/players", {"name": "A"})["token"]
        for value in ("easy", "Hard", "", None, 1, [], {}):
            for path in ("/games", "/duels"):
                with self.subTest(value=value, path=path):
                    self.assertEqual(self.request(
                        "POST", path, {"difficulty": value}, token)[0], 400)
        game = self.ok("POST", "/games", {"difficulty": "normal"})
        for colours in (["pink"] * 4, ["red"] * 5):
            self.assertEqual(self.request(
                "POST", f"/games/{game['id']}/guesses", {"guess": colours})[0], 400)


class OldDataTest(unittest.TestCase):
    def test_records_without_a_difficulty_are_normal(self):
        with tempfile.TemporaryDirectory() as folder:
            database = Database(folder)
            database.save(
                ("player", "p", {"name": "A", "account": False}),
                ("game", "g", {"secret": SECRET, "status": "in_progress",
                               "history": []}),
                ("duel", "d", {"status": "waiting", "turn": None, "winner": None,
                               "seats": [{"playerId": "p", "secret": None,
                                          "history": []}]}))
            players = PlayerStore(database)
            for state in (GameStore(database).state("g"),
                          DuelStore(database, players).state("d", players.get("p"))):
                self.assertEqual(
                    (state["difficulty"], state["maxGuesses"]),
                    ("normal", rules.NORMAL.max_guesses))
            database.close()


del SavedDataTest

if __name__ == "__main__":
    unittest.main()
