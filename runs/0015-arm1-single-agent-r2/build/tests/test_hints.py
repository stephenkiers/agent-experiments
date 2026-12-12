"""Hints are saved, and games saved before hints still load."""

import tempfile
import unittest

from codeduel import rules
from codeduel.game import GameStore
from codeduel.storage import Database

SECRET = ("red", "blue", "green", "yellow")


class SavedHintsTest(unittest.TestCase):
    def setUp(self):
        data = tempfile.TemporaryDirectory()
        self.addCleanup(data.cleanup)
        self.database = Database(data.name)
        self.addCleanup(self.database.close)

    def store(self):
        return GameStore(self.database, lambda difficulty: SECRET)

    def test_hints_survive_a_restart(self):
        game_id = self.store().create(rules.NORMAL)["id"]
        self.store().hint(game_id)
        state = self.store().state(game_id)
        self.assertEqual(state["hints"], [{"position": 0, "colour": "red"}])
        self.assertEqual(state["guessesLeft"], 7)
        self.assertEqual(self.store().hint(game_id)["position"], 1)

    def test_game_saved_before_hints(self):
        self.database.save(("game", "old", {
            "secret": SECRET, "status": "in_progress", "history": []}))
        state = self.store().state("old")
        self.assertEqual((state["hints"], state["guessesLeft"]), ([], 8))


if __name__ == "__main__":
    unittest.main()
