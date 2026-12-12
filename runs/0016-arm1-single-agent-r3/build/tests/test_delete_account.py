import tempfile
import threading

from codeduel.server import create_server

from .test_duel_server import HOST_SECRET, DuelServerTest

LOGIN = {"username": "Ada", "password": "pass1"}


class DeleteAccountTest(DuelServerTest.__bases__[0]):
    call = DuelServerTest.call
    player = DuelServerTest.player

    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.data_dir = folder.name
        self.start()
        self.addCleanup(lambda: self.stop())

    def start(self):
        self.server = create_server("127.0.0.1", 0, self.data_dir)
        threading.Thread(target=self.server.serve_forever, daemon=True).start()

    def stop(self):
        self.server.shutdown()
        self.server.server_close()

    def test_delete(self):
        ada = self.call("POST", "/accounts", body=LOGIN)[1]
        ben = self.player("Ben")
        waiting = self.call("POST", "/duels", ada)[1]["id"]
        active = self.call("POST", "/duels", ada)[1]["id"]
        self.call("POST", f"/duels/{active}/join", ben)
        self.call("POST", f"/duels/{active}/secret", ada, {"secret": HOST_SECRET})

        for body in ({}, {"password": "nope"}, {"password": 1}):
            self.assertEqual(self.call("POST", "/me/delete", ada, body)[0], 403)
        self.assertEqual(self.call("POST", "/me/delete", ben, {"password": "x"})[0], 409)
        self.assertEqual(self.call("POST", "/me/delete", body=LOGIN)[0], 401)
        self.assertEqual(self.call("POST", "/me/delete", ada, LOGIN), (200, {"ok": True}))

        for restarted in (False, True):
            if restarted:
                self.stop()
                self.start()
            self.assertEqual(self.call("GET", "/me", ada)[0], 401)
            self.assertEqual(self.call("GET", f"/duels/{waiting}", ben)[0], 404)
            self.assertEqual(self.call("GET", "/lobby", ben)[1], {"duels": []})
            state = self.call("GET", f"/duels/{active}", ben)[1]
            self.assertEqual(
                (state["status"], state["winner"], state["forfeitedBy"], state["players"][0]["name"]),
                ("finished", ben["playerId"], ada["playerId"], "deleted player"),
            )
            self.assertEqual(self.call("POST", f"/duels/{active}/rematch", ben)[0], 409)
            self.assertEqual(self.call("GET", f"/players/{ada['playerId']}/stats", ben)[0], 404)
            self.assertEqual(self.call("GET", f"/players/{ben['playerId']}/stats", ben)[1]["won"], 1)
            self.assertEqual(self.call("GET", "/leaderboard")[1], {"leaders": []})

        self.assertEqual(self.call("POST", "/login", body=LOGIN)[0], 401)
        status, again = self.call("POST", "/accounts", body=LOGIN)
        self.assertEqual(status, 201)
        self.assertNotEqual(again["playerId"], ada["playerId"])
