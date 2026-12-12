"""The leaderboard."""

import unittest

from tests.test_duel_server import DuelServerTest

CODE = ["red", "red", "blue", "green"]


class LeaderboardTest(unittest.TestCase):
    setUp = DuelServerTest.setUp
    call = DuelServerTest.call
    player = DuelServerTest.player

    def account(self, name):
        body = {"username": name, "password": "1234"}
        status, player = self.call("POST", "/accounts", body=body)
        self.assertEqual(status, 201)
        return player

    def beat(self, winner, loser):
        """The loser hosts a duel and gives up."""
        path = "/duels/" + self.call("POST", "/duels", loser)[1]["id"]
        self.call("POST", path + "/join", winner)
        self.assertEqual(self.call("POST", path + "/forfeit", loser)[0], 200)

    def draw(self, host, joiner):
        path = "/duels/" + self.call("POST", "/duels", host)[1]["id"]
        self.call("POST", path + "/join", joiner)
        for player in (host, joiner):
            self.call("POST", path + "/secret", player, {"secret": CODE})
        for player in (joiner, host):
            self.call("POST", path + "/guesses", player, {"guess": CODE})

    def leaders(self):
        status, body = self.call("GET", "/leaderboard")
        self.assertEqual(status, 200)
        return body["leaders"]

    def test_order_and_who_is_listed(self):
        self.assertEqual(self.leaders(), [])
        zed, amy, bea, cat, dan = map(self.account, ("zed", "amy", "Bea", "cat", "dan"))
        guest = self.player("Guest")
        for loser in (guest, dan, dan):
            self.beat(zed, loser)  # 3 wins
        for winner in (amy, bea, cat):
            self.beat(winner, dan)  # 1 win each
        self.beat(guest, amy)  # amy has a loss; guests are never listed
        self.draw(cat, dan)

        rows = self.leaders()
        self.assertEqual(
            [(r["name"], r["won"], r["lost"], r["drawn"]) for r in rows],
            [("zed", 3, 0, 0), ("Bea", 1, 0, 0), ("cat", 1, 0, 1), ("amy", 1, 1, 0)],
        )
        self.assertEqual(rows[0]["playerId"], zed["playerId"])

    def test_at_most_ten(self):
        loser = self.player("Loser")
        for number in range(11):
            self.beat(self.account(f"player{number:02}"), loser)
        self.assertEqual(
            [r["name"] for r in self.leaders()], [f"player{n:02}" for n in range(10)]
        )


if __name__ == "__main__":
    unittest.main()
