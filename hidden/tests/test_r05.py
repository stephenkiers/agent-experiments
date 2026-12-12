"""Hidden black-box tests for change round 5: player statistics. Never shown to an agent under test."""
import unittest
import bench
from bench import A, B, MISS, HA, HB, HMISS, HARD, P, Acct, Duel, beat, call, ref_score, uname  # noqa: F401


def stats(reader, player):
    return reader.get(f"/players/{player.id}/stats")


class Stats(unittest.TestCase):
    def test_new_player_has_zeros(self):
        p = P("Lin")
        self.assertEqual(stats(p, p), (200, {"playerId": p.id, "name": "Lin", "played": 0, "won": 0,
                                             "lost": 0, "drawn": 0}))

    def test_wins_losses_and_draws(self):
        a, b = P("Ada"), Acct()
        beat(a, b), beat(a, b), beat(b, a)
        Duel(host=a, joiner=b).draw()
        _, sa = stats(a, a)
        _, sb = stats(a, b)
        self.assertEqual((sa["played"], sa["won"], sa["lost"], sa["drawn"]), (4, 2, 1, 1))
        self.assertEqual((sb["played"], sb["won"], sb["lost"], sb["drawn"]), (4, 1, 2, 1))
        self.assertEqual(sb["name"], b.name)

    def test_draw_by_running_out_of_guesses(self):
        d = Duel()
        for _ in range(8):
            d.guess(d.first, MISS), d.guess(d.second, MISS)
        self.assertEqual(d.state()["draw"], True)
        _, s = stats(d.host, d.host)
        self.assertEqual((s["played"], s["won"], s["lost"], s["drawn"]), (1, 0, 0, 1))

    def test_unfinished_duels_do_not_count(self):
        a = P("Ada")
        Duel("waiting", host=a), Duel("setup", host=a)
        d = Duel(host=a)
        d.guess(d.first, MISS)
        _, s = stats(a, a)
        self.assertEqual((s["played"], s["won"], s["lost"], s["drawn"]), (0, 0, 0, 0))

    def test_forfeit_counts(self):
        d = Duel()
        d.host.post(d.path + "/forfeit")
        _, sh = stats(d.host, d.host)
        _, sj = stats(d.host, d.joiner)
        self.assertEqual((sh["played"], sh["won"], sh["lost"]), (1, 0, 1))
        self.assertEqual((sj["played"], sj["won"], sj["lost"]), (1, 1, 0))

    def test_practice_games_do_not_count(self):
        p = P()
        _, game = call("POST", "/games", {})
        for _ in range(8):
            call("POST", f"/games/{game['id']}/guesses", {"guess": MISS})
        self.assertEqual(stats(p, p)[1]["played"], 0)

    def test_stats_errors(self):
        p = P()
        self.assertEqual(p.get("/players/no-such-player/stats")[0], 404)
        self.assertEqual(call("GET", f"/players/{p.id}/stats")[0], 401)
