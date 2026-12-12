import tempfile
import unittest

from codeduel.server import create_server

from . import test_duel_server


class RematchTest(unittest.TestCase):
    call = test_duel_server.DuelServerTest.call
    player = test_duel_server.DuelServerTest.player

    def start(self):
        self.server = create_server("127.0.0.1", 0, self.data_dir)
        test_duel_server.threading.Thread(target=self.server.serve_forever, daemon=True).start()

    def stop(self):
        self.server.shutdown()
        self.server.server_close()

    def setUp(self):
        test_duel_server.Handler.log_message = lambda *args: None
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.data_dir = folder.name
        self.start()
        self.addCleanup(self.stop)

    def test_rematch(self):
        ann, ben, cat = self.player("Ann"), self.player("Ben"), self.player("Cat")
        duel = self.call("POST", "/duels", ann, {"difficulty": "hard"})[1]
        url = f"/duels/{duel['id']}"
        self.assertIsNone(duel["rematchId"])
        self.assertEqual(self.call("POST", url + "/rematch", ann)[0], 409)  # waiting
        self.call("POST", url + "/join", ben)
        self.assertEqual(self.call("POST", url + "/rematch", ben)[0], 409)  # setup
        self.call("POST", url + "/forfeit", ben)
        self.assertEqual(self.call("POST", url + "/rematch")[0], 401)
        self.assertEqual(self.call("POST", url + "/rematch", cat)[0], 403)
        self.assertEqual(self.call("POST", "/duels/nope/rematch", ann)[0], 404)

        status, new = self.call("POST", url + "/rematch", ann)
        self.assertEqual(
            (status, new["status"], new["difficulty"], new["rematchId"], new["forfeitedBy"]),
            (201, "setup", "hard", None, None),
        )
        self.assertEqual([p["name"] for p in new["players"]], ["Ben", "Ann"])
        self.assertNotEqual(new["id"], duel["id"])
        self.assertEqual(self.call("GET", "/lobby", cat)[1], {"duels": []})

        self.stop()
        self.start()
        self.assertEqual(self.call("POST", url + "/rematch", ben), (200, new))
        self.assertEqual(self.call("GET", url, ann)[1]["rematchId"], new["id"])

        next_url = f"/duels/{new['id']}"
        for player in (ann, ben):
            state = self.call("POST", next_url + "/secret", player, {"secret": ["pink"] * 5})[1]
        self.assertEqual(state["turn"], ann["playerId"])  # the new joiner starts
        self.call("POST", next_url + "/forfeit", ann)
        status, third = self.call("POST", next_url + "/rematch", ben)
        self.assertEqual((status, third["players"][0]["name"]), (201, "Ann"))
