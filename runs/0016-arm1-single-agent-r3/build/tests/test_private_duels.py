import unittest

from tests.test_duel_server import DuelServerTest


class PrivateDuelTest(unittest.TestCase):
    setUp = DuelServerTest.setUp
    call = DuelServerTest.call
    player = DuelServerTest.player

    def test_private_duel(self):
        host, friend, other = self.player("Ann"), self.player("Ben"), self.player("Cat")
        status, duel = self.call("POST", "/duels", host, {"private": True, "difficulty": "hard"})
        self.assertEqual((status, duel["private"], duel["difficulty"]), (201, True, "hard"))
        self.assertRegex(duel["code"], r"\A[A-Z0-9]{6}\Z")
        self.assertEqual(self.call("GET", "/lobby", other)[1], {"duels": []})
        url = f"/duels/{duel['id']}"
        for player in (host, friend):
            self.assertEqual(self.call("POST", url + "/join", player)[0], 403)

        def by_code(player, code):
            return self.call("POST", "/duels/join-by-code", player, {"code": code})

        self.assertEqual(by_code(None, duel["code"])[0], 401)
        for code in ("nope", "", None, 5):
            self.assertEqual(by_code(friend, code)[0], 404, code)
        self.assertEqual(by_code(host, duel["code"])[0], 409)
        status, joined = by_code(friend, duel["code"].lower())
        self.assertEqual((status, joined["status"], joined["code"]), (200, "setup", duel["code"]))
        self.assertEqual(by_code(other, duel["code"])[0], 409)

        self.call("POST", url + "/forfeit", host)
        status, rematch = self.call("POST", url + "/rematch", friend)
        self.assertEqual((status, rematch["private"]), (201, True))
        self.assertNotEqual(rematch["code"], duel["code"])

    def test_public_by_default(self):
        host = self.player("Ann")
        duel = self.call("POST", "/duels", host)[1]
        self.assertEqual((duel["private"], duel["code"]), (False, None))
        for value in ("true", 1, None):
            self.assertEqual(self.call("POST", "/duels", host, {"private": value})[0], 400)


if __name__ == "__main__":
    unittest.main()
