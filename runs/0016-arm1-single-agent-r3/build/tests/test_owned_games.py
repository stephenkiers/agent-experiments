"""Practice games that belong to a player."""

import json
import tempfile
import threading
import unittest
from http.client import HTTPConnection

from codeduel.server import Handler, create_server

GUESS = {"guess": ["red"] * 4}


class OwnedGamesTest(unittest.TestCase):
    def setUp(self):
        Handler.log_message = lambda *args: None
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.data_dir = folder.name
        self.start()
        self.addCleanup(self.stop)

    def start(self):
        self.server = create_server("127.0.0.1", 0, self.data_dir)
        threading.Thread(target=self.server.serve_forever, daemon=True).start()

    def stop(self):
        self.server.shutdown()
        self.server.server_close()

    def call(self, method, path, auth=None, body=None):
        connection = HTTPConnection(*self.server.server_address, timeout=5)
        headers = {} if auth is None else {"Authorization": auth}
        connection.request(method, path, body and json.dumps(body), headers)
        response = connection.getresponse()
        result = response.status, json.loads(response.read())
        connection.close()
        return result

    def player(self, name):
        player = self.call("POST", "/players", body={"name": name})[1]
        return player["playerId"], "Bearer " + player["token"]

    def statuses(self, game_id, auth):
        url = f"/games/{game_id}"
        return [
            self.call("GET", url, auth)[0],
            self.call("POST", url + "/guesses", auth, GUESS)[0],
            self.call("POST", url + "/hint", auth)[0],
        ]

    def test_only_the_owner_may_read_or_play(self):
        (ann_id, ann), (_, ben) = self.player("Ann"), self.player("Ben")
        first = self.call("POST", "/games", ann)[1]
        second = self.call("POST", "/games", ann)[1]
        anonymous = self.call("POST", "/games")[1]
        self.assertEqual((first["owner"], anonymous["owner"]), (ann_id, None))

        for auth, status in ((None, 401), ("Bearer nope", 401), (ben, 403)):
            self.assertEqual(self.statuses(first["id"], auth), [status] * 3, auth)
        self.assertEqual(self.statuses(first["id"], ann), [200] * 3)
        for auth in (None, "Bearer nope", ben):
            self.assertEqual(self.statuses(anonymous["id"], auth)[0], 200, auth)

        for header in ("", "Bearer nope", "Basic abc"):
            self.assertEqual(self.call("POST", "/games", header)[0], 401, header)
        self.assertEqual(self.call("GET", "/me/games")[0], 401)
        self.assertEqual(self.call("GET", "/me/games", ben), (200, {"games": []}))

        def check():
            games = self.call("GET", "/me/games", ann)[1]["games"]
            self.assertEqual([g["id"] for g in games], [first["id"], second["id"]])
            self.assertEqual(games[0], self.call("GET", f"/games/{first['id']}", ann)[1])
            self.assertEqual(self.statuses(second["id"], ben)[0], 403)

        check()
        self.stop()
        self.start()
        check()


if __name__ == "__main__":
    unittest.main()
