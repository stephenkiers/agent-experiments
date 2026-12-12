import json
import tempfile
import unittest

from codeduel import api


class PrivateDuelTest(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.folder = folder.name
        self.start()
        self.host, self.friend, self.other = map(self.sign_in, ("Ann", "Ben", "Cat"))

    def start(self):
        self.app = api.App(self.folder)
        self.addCleanup(self.app.database.close)

    def call(self, method, path, token="", **body):
        return api.handle(
            self.app, method, path, json.dumps(body).encode(), f"Bearer {token}"
        )

    def sign_in(self, name):
        return self.call("POST", "/players", name=name)[1]["token"]

    def create(self, **body):
        return self.call("POST", "/duels", self.host, **body)[1]

    def join_by_code(self, code, token):
        return self.call("POST", "/duels/join-by-code", token, code=code)

    def test_public_by_default(self):
        duel = self.create()
        self.assertEqual((duel["private"], duel["code"]), (False, None))

    def test_private_is_hidden_and_joined_only_by_code(self):
        duel = self.create(private=True, difficulty="hard")
        self.assertRegex(duel["code"], r"\A[A-Z0-9]{6}\Z")
        self.assertEqual(duel["difficulty"], "hard")
        self.assertEqual(self.call("GET", "/lobby", self.friend)[1], {"duels": []})
        path = f"/duels/{duel['id']}/join"
        self.assertEqual(self.call("POST", path, self.friend)[0], 403)
        self.assertEqual(self.join_by_code(duel["code"], self.host)[0], 409)
        status, joined = self.join_by_code(duel["code"].lower(), self.friend)
        self.assertEqual((status, joined["status"]), (200, "setup"))
        self.assertEqual(self.join_by_code(duel["code"], self.other)[0], 409)

    def test_bad_requests(self):
        self.create()
        for code in ("nosuch!", None, 5):
            self.assertEqual(self.join_by_code(code, self.friend)[0], 404)
        self.assertEqual(self.join_by_code("ABC123", "")[0], 401)
        status, _ = self.call("POST", "/duels", self.host, private="yes")
        self.assertEqual(status, 400)

    def test_code_survives_a_restart_and_rematch_gets_a_new_one(self):
        duel = self.create(private=True)
        self.start()
        self.assertEqual(self.join_by_code(duel["code"], self.friend)[0], 200)
        path = f"/duels/{duel['id']}"
        self.call("POST", f"{path}/forfeit", self.friend)
        rematch = self.call("POST", f"{path}/rematch", self.host)[1]
        self.assertTrue(rematch["private"])
        self.assertNotEqual(rematch["code"], duel["code"])
