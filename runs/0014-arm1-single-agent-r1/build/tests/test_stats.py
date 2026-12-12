"""Checks player statistics over real HTTP."""

from . import test_duels, test_http


class StatsTest(test_http.ServerTestCase):
    player = test_duels.DuelTest.player
    as_ = test_duels.DuelTest.as_

    def stats(self, about, asker=None):
        path = f"/players/{about['playerId']}/stats"
        return self.as_(asker or about, "GET", path)

    def tally(self, player):
        status, stats = self.stats(player)
        self.assertEqual(status, 200)
        return tuple(stats[key] for key in ("played", "won", "lost", "drawn"))

    def duel(self, host, joiner):
        path = "/duels/" + self.as_(host, "POST", "/duels")[1]["id"]
        self.as_(joiner, "POST", path + "/join")
        return path

    def test_only_finished_duels_count(self):
        ada, bo = self.player("Ada"), self.player("Bo")
        self.assertEqual(self.stats(bo, asker=ada), (200, {
            "playerId": bo["playerId"], "name": "Bo",
            "played": 0, "won": 0, "lost": 0, "drawn": 0}))
        self.as_(ada, "POST", "/duels")  # waiting
        self.call("POST", "/games")
        forfeited = self.duel(ada, bo)
        self.assertEqual(self.tally(ada), (0, 0, 0, 0))
        self.as_(bo, "POST", forfeited + "/forfeit")
        self.assertEqual(self.tally(ada), (1, 1, 0, 0))
        self.assertEqual(self.tally(bo), (1, 0, 1, 0))

        drawn = self.duel(ada, bo)
        code = {"secret": ["red"] * 4}
        self.as_(ada, "POST", drawn + "/secret", code)
        self.as_(bo, "POST", drawn + "/secret", code)
        for player in (bo, ada):
            self.as_(player, "POST", drawn + "/guesses", {"guess": ["red"] * 4})
        self.assertEqual(self.tally(ada), (2, 1, 0, 1))
        self.assertEqual(self.tally(bo), (2, 0, 1, 1))

    def test_errors(self):
        ada = self.player("Ada")
        self.assertEqual(self.stats({**ada, "playerId": "nope"})[0], 404)
        for path in (f"/players/{ada['playerId']}/stats", "/players/nope/stats"):
            self.assertEqual(self.call("GET", path)[0], 401)
