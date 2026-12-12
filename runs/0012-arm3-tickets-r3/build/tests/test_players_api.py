import json
import unittest

from codeduel.api import Api
from codeduel.store import GameStore, PlayerStore

BAD_NAME = (400, {"error": "Pick a name with 1 to 20 characters."})
UNKNOWN_PLAYER = (
    401, {"error": "We don't know who you are. Pick a name first."})


class PlayerStoreTest(unittest.TestCase):
    def test_create_then_find(self):
        store = PlayerStore()
        player, token = store.create("Ana")
        self.assertEqual(player.name, "Ana")
        self.assertNotEqual(player.id, token)
        self.assertEqual(store.find(token), player)

    def test_unknown_token(self):
        store = PlayerStore()
        player, _ = store.create("Ana")
        self.assertIsNone(store.find("nope"))
        self.assertIsNone(store.find(player.id))

    def test_two_players_with_one_name(self):
        store = PlayerStore()
        first, first_token = store.create("Ana")
        second, second_token = store.create("Ana")
        self.assertNotEqual(first.id, second.id)
        self.assertNotEqual(first_token, second_token)
        self.assertEqual(store.find(first_token), first)
        self.assertEqual(store.find(second_token), second)


class PlayersApiTest(unittest.TestCase):
    def setUp(self):
        self.players = PlayerStore()
        self.api = Api(GameStore(), self.players)

    def post(self, body):
        return self.api.handle("POST", "/players", body)

    def test_create(self):
        status, view = self.post(b'{"name": "  Ana ", "extra": 1}')
        self.assertEqual(status, 201)
        self.assertEqual(set(view), {"playerId", "token", "name"})
        self.assertEqual(view["name"], "Ana")
        player = self.players.find(view["token"])
        self.assertEqual((player.id, player.name), (view["playerId"], "Ana"))

    def test_bad_name(self):
        long_name = json.dumps({"name": "a" * 21}).encode()
        for body in (b"", b"not json", b"[]", b'"Ana"', b"{}",
                     b'{"name": ""}', b'{"name": "  "}', b'{"name": 5}',
                     b'{"name": null}', long_name):
            with self.subTest(body=body):
                self.assertEqual(self.post(body), BAD_NAME)

    def test_wrong_method(self):
        self.assertEqual(self.api.handle("GET", "/players", b"")[0], 405)


class AuthenticationTest(unittest.TestCase):
    def setUp(self):
        self.api = Api(GameStore())
        self.api._routes += ((r"/private/([^/]+)", "GET", self.private, True),)
        self.token = self.api.handle(
            "POST", "/players", b'{"name": "Ana"}')[1]["token"]

    def private(self, player, body, item):
        return 200, {"name": player.name, "item": item}

    def get(self, authorization, path="/private/x", method="GET"):
        return self.api.handle(method, path, b"", authorization)

    def test_valid_token(self):
        for scheme in ("Bearer", "bearer", "BEARER"):
            with self.subTest(scheme=scheme):
                self.assertEqual(self.get(scheme + " " + self.token),
                                 (200, {"name": "Ana", "item": "x"}))

    def test_rejected(self):
        for header in (None, "", "Bearer", "Bearer ", self.token,
                       "Basic " + self.token, "Bearer nope",
                       "Bearer %s extra" % self.token,
                       "Bearer" + self.token):
            with self.subTest(header=header):
                self.assertEqual(self.get(header), UNKNOWN_PLAYER)

    def test_path_and_method_are_checked_first(self):
        self.assertEqual(self.get(None, path="/nope")[0], 404)
        self.assertEqual(self.get(None, method="POST")[0], 405)

    def test_practice_ignores_the_header(self):
        for header in (None, "Bearer " + self.token, "Bearer nope", "junk"):
            with self.subTest(header=header):
                self.assertEqual(
                    self.get(header, "/health")[0], 200)
                status, game = self.get(header, "/games", "POST")
                self.assertEqual(status, 201)
                path = "/games/" + game["id"]
                self.assertEqual(self.get(header, path)[0], 200)
                self.assertEqual(self.api.handle(
                    "POST", path + "/guesses",
                    b'{"guess": ["red", "red", "red", "red"]}', header)[0],
                    200)


if __name__ == "__main__":
    unittest.main()
