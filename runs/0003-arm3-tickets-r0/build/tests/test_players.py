import unittest

from codeduel.players import InvalidName, PlayerStore, parse_name

MESSAGE = "Pick a name with 1 to 20 characters."


class ParseNameTest(unittest.TestCase):
    def test_accepted(self):
        family = "\U0001F469‍\U0001F467"
        for name in ("A", "a" * 20, "Zoë", "\U0001F600", family, "Mary Jane"):
            with self.subTest(name=name):
                self.assertEqual(parse_name(name), name)

    def test_trimmed(self):
        self.assertEqual(parse_name("  Sam \n"), "Sam")
        self.assertEqual(parse_name(" " + "a" * 20 + " "), "a" * 20)

    def test_rejected(self):
        bad = ("", "   ", "a" * 21, None, 5, ["Sam"], "a\x00b", "a\nb",
               "a\ud800", "‍", "​​")
        for name in bad:
            with self.subTest(name=name):
                with self.assertRaises(InvalidName) as caught:
                    parse_name(name)
                self.assertEqual(str(caught.exception), MESSAGE)


class PlayerStoreTest(unittest.TestCase):
    def test_find(self):
        store = PlayerStore()
        sam, sam_token = store.register(" Sam ")
        other, other_token = store.register("Sam")
        self.assertEqual(sam.name, "Sam")
        self.assertNotEqual(sam.id, other.id)
        self.assertNotEqual(sam_token, other_token)
        self.assertNotEqual(sam_token, sam.id)
        self.assertEqual(store.find(sam_token), sam)
        self.assertEqual(store.find(other_token), other)
        self.assertIsNone(store.find("nope"))
        self.assertIsNone(store.find(sam.id))

    def test_bad_name_is_not_registered(self):
        with self.assertRaises(InvalidName):
            PlayerStore().register("")


if __name__ == "__main__":
    unittest.main()
