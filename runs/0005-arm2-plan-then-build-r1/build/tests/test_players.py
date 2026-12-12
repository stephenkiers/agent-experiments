import unittest

from codeduel.players import InvalidName, PlayerStore


class PlayerStoreTest(unittest.TestCase):
    def setUp(self):
        self.store = PlayerStore()

    def test_names(self):
        self.assertEqual(self.store.register("  Ann  ")[0].name, "Ann")
        self.assertEqual(self.store.register(" " + "a" * 20 + " ")[0].name, "a" * 20)
        for bad in ("", "   ", "a" * 21, None, 7, ["Ann"]):
            with self.subTest(bad=bad), self.assertRaises(InvalidName):
                self.store.register(bad)

    def test_duplicate_names_are_different_players(self):
        first, first_token = self.store.register("Ann")
        second, second_token = self.store.register("Ann")
        self.assertNotEqual(first.id, second.id)
        self.assertNotEqual(first_token, second_token)
        self.assertEqual(self.store.by_token(first_token), first)
        self.assertEqual(self.store.by_token(second_token), second)
        self.assertIsNone(self.store.by_token("nope"))
