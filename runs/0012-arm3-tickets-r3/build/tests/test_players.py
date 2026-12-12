import unittest

from codeduel.players import InvalidName, Player, parse_name


class ParseNameTest(unittest.TestCase):
    def assert_rejected(self, *values):
        for value in values:
            with self.subTest(value=value):
                with self.assertRaises(InvalidName) as caught:
                    parse_name(value)
                self.assertEqual(str(caught.exception),
                                 "Pick a name with 1 to 20 characters.")

    def test_player_fields(self):
        self.assertEqual(Player("p1", "Ada"), ("p1", "Ada"))

    def test_trims_surrounding_whitespace(self):
        self.assertEqual(parse_name("  Ada Lovelace\n"), "Ada Lovelace")

    def test_length_limits(self):
        self.assertEqual(parse_name("a"), "a")
        self.assertEqual(parse_name("a" * 20), "a" * 20)
        self.assertEqual(parse_name(" " + "a" * 20 + " "), "a" * 20)
        self.assert_rejected("a" * 21, "", "   ")

    def test_not_a_string(self):
        self.assert_rejected(None, 7, True, ["Ada"], {"name": "Ada"})

    def test_banned_characters(self):
        codes = [0x00, 0x0A, 0x7F, 0xD800, 0x2028, 0x2029,
                 *range(0x202A, 0x202F), *range(0x2066, 0x206A)]
        self.assert_rejected(*("a%sb" % chr(code) for code in codes))

    def test_nothing_visible(self):
        self.assert_rejected("​", "‍‍", "́")

    def test_other_scripts_and_emoji(self):
        for name in ("Зоя", "小明", "زينب", "🦊", "👩‍🚀", "7", "!"):
            with self.subTest(name=name):
                self.assertEqual(parse_name(name), name)


if __name__ == "__main__":
    unittest.main()
