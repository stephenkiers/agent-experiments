"""Player statistics."""

import unittest

from tests.test_duel_server import DuelServerTest

CODE = ["red", "red", "blue", "green"]
MISS = ["pink"] * 4
WRONG = ["yellow"] * 4


class StatsTest(unittest.TestCase):
    setUp = DuelServerTest.setUp
    call = DuelServerTest.call
    player = DuelServerTest.player

    def stats(self, player, caller=None):
        status, body = self.call("GET", f"/players/{player['playerId']}/stats", caller or player)
        self.assertEqual(status, 200)
        return [body[k] for k in ("played", "won", "lost", "drawn")]

    def duel(self, host, joiner):
        path = "/duels/" + self.call("POST", "/duels", host)[1]["id"]
        self.call("POST", path + "/join", joiner)
        for player in (host, joiner):
            self.call("POST", path + "/secret", player, {"secret": CODE})
        return path + "/"

    def test_stats(self):
        ada, bob = self.player("Ada"), self.player("Bob")
        self.assertEqual(self.stats(ada), [0, 0, 0, 0])

        won = self.duel(ada, bob)
        self.assertEqual(self.stats(ada), [0, 0, 0, 0])  # unfinished
        self.call("POST", won + "guesses", bob, {"guess": CODE})
        self.call("POST", won + "guesses", ada, {"guess": WRONG})

        drawn = self.duel(ada, bob)
        self.call("POST", drawn + "guesses", bob, {"guess": CODE})
        self.call("POST", drawn + "guesses", ada, {"guess": CODE})

        self.call("POST", self.duel(ada, bob) + "forfeit", bob)

        self.assertEqual(self.stats(ada, bob), [3, 1, 1, 1])
        self.assertEqual(self.stats(bob), [3, 1, 1, 1])

    def test_errors(self):
        ada = self.player("Ada")
        self.assertEqual(self.call("GET", "/players/nobody/stats", ada)[0], 404)
        self.assertEqual(self.call("GET", f"/players/{ada['playerId']}/stats")[0], 401)
        self.assertEqual(self.call("GET", "/players/nobody/stats")[0], 401)


if __name__ == "__main__":
    unittest.main()
