"""Checks who is on the leaderboard and in what order."""

from . import test_http


class LeaderboardTest(test_http.ServerTestCase):
    def sign_up(self, name):
        body = {"username": name, "password": "pass"}
        return self.call("POST", "/accounts", body)[1]

    def guest(self, name):
        return self.call("POST", "/players", {"name": name})[1]

    def beat(self, winner, loser):
        """The loser hosts, joins nothing else and gives up."""
        duel = self.call("POST", "/duels", token=loser["token"])[1]
        path = f"/duels/{duel['id']}"
        self.call("POST", path + "/join", token=winner["token"])
        self.call("POST", path + "/forfeit", token=loser["token"])

    def leaders(self):
        status, body = self.call("GET", "/leaderboard")
        self.assertEqual(status, 200)
        return body["leaders"]

    def test_order_and_who_is_listed(self):
        self.assertEqual(self.leaders(), [])
        cy, bo, ada, dee = map(self.sign_up, ("cy_", "Bob", "ada", "Dee"))
        guest = self.guest("Gus")
        self.beat(cy, guest)
        self.beat(cy, guest)
        self.beat(bo, guest)
        self.beat(ada, guest)
        self.beat(dee, guest)
        self.beat(guest, dee)
        self.beat(guest, dee)
        self.assertEqual(
            [(row["name"], row["won"], row["lost"], row["drawn"]) for row in self.leaders()],
            [("cy_", 2, 0, 0), ("ada", 1, 0, 0), ("Bob", 1, 0, 0), ("Dee", 1, 2, 0)],
        )
        self.assertEqual(self.leaders()[0]["playerId"], cy["playerId"])

    def test_at_most_ten(self):
        guest = self.guest("Gus")
        for number in range(11):
            self.beat(self.sign_up(f"kid{number:02}"), guest)
        self.assertEqual([row["name"] for row in self.leaders()],
                         [f"kid{number:02}" for number in range(10)])
