import json
import tempfile
import unittest

from codeduel import api


class OwnedGamesTest(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.folder = folder.name
        self.app = api.App(self.folder)
        self.addCleanup(lambda: self.app.database.close())

    def call(self, method, path, token=None, body=None):
        header = None if token is None else f"Bearer {token}"
        raw = b"" if body is None else json.dumps(body).encode()
        return api.handle(self.app, method, path, raw, header)

    def player(self, name):
        return self.call("POST", "/players", body={"name": name})[1]

    def test_only_the_owner_may_use_an_owned_game(self):
        ada, bob = self.player("Ada"), self.player("Bob")
        game = self.call("POST", "/games", ada["token"])[1]
        self.assertEqual(game["owner"], ada["playerId"])
        path = f"/games/{game['id']}"
        for method, url in (
            ("GET", path),
            ("POST", path + "/guesses"),
            ("POST", path + "/hint"),
        ):
            self.assertEqual(self.call(method, url)[0], 401)
            self.assertEqual(self.call(method, url, "nonsense")[0], 401)
            self.assertEqual(self.call(method, url, bob["token"])[0], 403)
        self.assertEqual(self.call("POST", path + "/hint", ada["token"])[0], 200)

    def test_anonymous_games_and_bad_headers(self):
        ada = self.player("Ada")
        game = self.call("POST", "/games")[1]
        self.assertIsNone(game["owner"])
        for token in (None, "nonsense", ada["token"]):
            self.assertEqual(self.call("GET", f"/games/{game['id']}", token)[0], 200)
        self.assertEqual(self.call("POST", "/games", "nonsense")[0], 401)
        self.assertEqual(api.handle(self.app, "POST", "/games", b"", "")[0], 401)

    def test_my_games_oldest_first_and_kept_after_restart(self):
        ada = self.player("Ada")
        ids = [self.call("POST", "/games", ada["token"])[1]["id"] for _ in range(3)]
        self.call("POST", "/games")
        self.call("POST", f"/games/{ids[0]}/hint", ada["token"])
        self.app.database.close()
        self.app = api.App(self.folder)
        status, listed = self.call("GET", "/me/games", ada["token"])
        self.assertEqual(status, 200)
        self.assertEqual([game["id"] for game in listed["games"]], ids)
        self.assertEqual(self.call("GET", "/me/games")[0], 401)


if __name__ == "__main__":
    unittest.main()
