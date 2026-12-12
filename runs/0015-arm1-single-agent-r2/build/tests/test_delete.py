import unittest

from tests import test_duels as base


class DeleteTest(base.DuelTest.__base__):
    setUpClass = classmethod(base.DuelTest.setUpClass.__func__)
    tearDownClass = classmethod(base.DuelTest.tearDownClass.__func__)
    request = base.DuelTest.request

    def account(self, name):
        body = {"username": name, "password": "pass1"}
        return self.request("POST", "/accounts", body=body)[1]

    def test_delete(self):
        gone, other = self.account("gone"), self.account("other")
        waiting = self.request("POST", "/duels", gone)[1]["id"]
        active = self.request("POST", "/duels", other)[1]["id"]
        self.request("POST", f"/duels/{active}/join", gone)

        def delete(player, password):
            return self.request("POST", "/me/delete", player,
                                {"password": password})[0]

        self.assertEqual(delete(gone, "nope"), 403)
        self.assertEqual(delete(None, "pass1"), 401)
        guest = self.request("POST", "/players", body={"name": "G"})[1]
        self.assertEqual(delete(guest, "pass1"), 409)
        self.assertEqual(delete(gone, "pass1"), 200)

        self.assertEqual(self.request("GET", "/me", gone)[0], 401)
        login = {"username": "gone", "password": "pass1"}
        self.assertEqual(self.request("POST", "/login", body=login)[0], 401)
        self.assertEqual(
            self.request("GET", f"/duels/{waiting}", other)[0], 404)
        state = self.request("GET", f"/duels/{active}", other)[1]
        self.assertEqual(state["winner"], other["playerId"])
        self.assertEqual(state["forfeitedBy"], gone["playerId"])
        self.assertEqual(state["players"][1]["name"], "deleted player")
        self.assertEqual(
            self.request("POST", f"/duels/{active}/rematch", other)[0], 409)
        path = f"/players/{gone['playerId']}/stats"
        self.assertEqual(self.request("GET", path, other)[0], 404)
        path = f"/players/{other['playerId']}/stats"
        self.assertEqual(self.request("GET", path, other)[1]["won"], 1)
        leaders = self.request("GET", "/leaderboard")[1]["leaders"]
        self.assertEqual([p["name"] for p in leaders], ["other"])
        self.assertNotEqual(self.account("gone")["playerId"], gone["playerId"])

        # All of it survives a restart.
        again = base.create_server("127.0.0.1", 0, self.data_dir())
        self.addCleanup(again.server_close)
        self.assertTrue(again.players.get(gone["playerId"]).deleted)
        self.assertIsNone(again.players.find(gone["token"]))

    def data_dir(self):
        path = self.server.database._connection.execute(
            "PRAGMA database_list").fetchone()[2]
        return path.rsplit("/", 1)[0]


if __name__ == "__main__":
    unittest.main()
