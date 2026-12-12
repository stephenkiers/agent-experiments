import unittest

from codeduel.players import InvalidName, PlayerRegistry


class PlayerRegistryTest(unittest.TestCase):
    def setUp(self):
        self.players = PlayerRegistry()

    def test_name_is_stripped(self):
        player, _ = self.players.create("  Sam \n")
        self.assertEqual(player.name, "Sam")

    def test_accepted_names(self):
        family = "\U0001F468‍\U0001F469‍\U0001F467"
        flag = "\U0001F3F4\U000E0067\U000E0062\U000E0073\U000E0063\U000E0074\U000E007F"
        for name in ("a", "a" * 20, " " + "a" * 20 + " ", "Zoë", family, flag):
            with self.subTest(name=name):
                self.assertEqual(self.players.create(name)[0].name, name.strip())

    def test_refused_names(self):
        names = (
            "", "a" * 21, "   ", None, 7, True, ["Sam"], {},
            "Sa\nm", "Sa\x00m", "Sa m", "Sa m", "Sa‮m",
            "Sa\ud800m", "‍", "́",
        )
        for name in names:
            with self.subTest(name=name), self.assertRaises(InvalidName):
                self.players.create(name)

    def test_same_name_gets_different_ids_and_tokens(self):
        first, first_token = self.players.create("Sam")
        second, second_token = self.players.create("Sam")
        self.assertNotEqual(first.id, second.id)
        self.assertNotEqual(first_token, second_token)
        self.assertEqual(self.players.authenticate(first_token), first)
        self.assertEqual(self.players.authenticate(second_token), second)

    def test_bad_tokens(self):
        player, _ = self.players.create("Sam")
        for token in (None, "", "nope", "é", player.id):
            with self.subTest(token=token):
                self.assertIsNone(self.players.authenticate(token))


if __name__ == "__main__":
    unittest.main()
