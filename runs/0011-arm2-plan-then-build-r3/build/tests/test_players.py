import unittest

from codeduel.players import InvalidName, new_player, parse_name


class NameTest(unittest.TestCase):
    def test_valid(self):
        for value, name in [("Ann", "Ann"), ("  Ann Lee ", "Ann Lee"), ("a", "a"),
                            ("x" * 20, "x" * 20), (" " + "x" * 20 + " ", "x" * 20),
                            ("Zo\u00eb", "Zo\u00eb")]:
            with self.subTest(value=value):
                self.assertEqual(parse_name(value), name)

    def test_invalid(self):
        for value in ["", "   ", "x" * 21, None, 5, ["Ann"], "A\nn", "Ann\t",
                      "A\x00", "\ud800"]:
            with self.subTest(value=value), self.assertRaises(InvalidName):
                parse_name(value)

    def test_ids_and_tokens_differ(self):
        first, second = new_player("Ann"), new_player("Ann")
        self.assertNotEqual(first.id, second.id)
        self.assertNotEqual(first.token, second.token)
        self.assertNotEqual(first.id, first.token)
