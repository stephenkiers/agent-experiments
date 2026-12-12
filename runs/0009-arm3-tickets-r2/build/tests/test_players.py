import json
import unittest

from codeduel.api import handle
from codeduel.apiutil import authenticate
from codeduel.app import App
from codeduel.players import InvalidName, PlayerStore, parse_name


class ParseNameTest(unittest.TestCase):
    def test_accepted(self):
        family = "\U0001F468‍\U0001F469‍\U0001F467"  # joined emoji
        for value, name in [
            ("Ada", "Ada"), ("  Ada  ", "Ada"), ("a" * 20, "a" * 20),
            (" " * 3 + "a" * 20 + " " * 3, "a" * 20), (family, family),
            ("Zoë Ω", "Zoë Ω"), ("さくら", "さくら"), ("★ !", "★ !"),
        ]:
            with self.subTest(value=value):
                self.assertEqual(parse_name(value), name)

    def test_refused(self):
        for value in [
            None, 1, ["Ada"], "", "   ", "a" * 21, "A\nda", "A\x00da",
            "A da", "A da", "A\ud800", "​​", "​ ​",
        ]:
            with self.subTest(value=value):
                with self.assertRaises(InvalidName):
                    parse_name(value)


class PlayerStoreTest(unittest.TestCase):
    def test_equal_names_are_different_players(self):
        store = PlayerStore()
        first, first_token = store.register("Ada")
        second, second_token = store.register("Ada")
        self.assertNotEqual(first.id, second.id)
        self.assertNotEqual(first_token, second_token)
        self.assertNotEqual(first_token, first.id)
        self.assertEqual(store.by_token(first_token), first)
        self.assertEqual(store.by_token(second_token), second)
        self.assertIsNone(store.by_token("nope"))
        self.assertIsNone(store.by_token(first.id))


class AuthenticateTest(unittest.TestCase):
    def test_header_values(self):
        store = PlayerStore()
        player, token = store.register("Ada")
        for scheme in ("Bearer", "bearer", "BEARER"):
            self.assertEqual(authenticate(store, f"{scheme} {token}"), player)
        for value in (None, "", token, f"Basic {token}", "Bearer", "Bearer ",
                      "Bearer nope"):
            with self.subTest(value=value):
                self.assertIsNone(authenticate(store, value))


class RegisterTest(unittest.TestCase):
    def setUp(self):
        self.app = App()

    def register(self, body):
        return handle(self.app, "POST", "/players", body)

    def test_created(self):
        status, payload = self.register(json.dumps({"name": " Ada "}).encode())
        self.assertEqual(status, 201)
        self.assertEqual(set(payload), {"playerId", "token", "name"})
        self.assertEqual(payload["name"], "Ada")
        player = self.app.players.by_token(payload["token"])
        self.assertEqual((player.id, player.name), (payload["playerId"], "Ada"))

    def test_bad_requests(self):
        for body in (b"", b"nope", b"[]", b"{}", b'{"name": ""}',
                     b'{"name": "  "}', b'{"name": 5}', b'{"name": null}'):
            with self.subTest(body=body):
                status, payload = self.register(body)
                self.assertEqual(status, 400)
                self.assertEqual(list(payload), ["error"])


if __name__ == "__main__":
    unittest.main()
