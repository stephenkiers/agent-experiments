import json
import threading
import unittest

from codeduel.api import Api
from codeduel.store import GameStore

SECRET = ["red", "blue", "green", "yellow"]
WRONG = ["purple"] * 4
GAME_KEYS = {"id", "status", "maxGuesses", "guessesLeft", "guesses"}
GUESS_KEYS = {"feedback", "status", "guessesLeft"}
UNKNOWN_GAME = (404, {"error": "We can't find that game."})
GAME_OVER = (
    409, {"error": "This game is over. Start a new one to keep playing."})
UNREADABLE = (
    400, {"error": "We couldn't read your guess. Please try again."})


class ApiTest(unittest.TestCase):
    def setUp(self):
        self.api = Api(GameStore(secret_factory=lambda: tuple(SECRET)))
        self.id = self.new_game()

    def new_game(self):
        return self.api.handle("POST", "/games", b"")[1]["id"]

    def post(self, body, game_id=None):
        path = "/games/%s/guesses" % (game_id or self.id)
        return self.api.handle("POST", path, body)

    def guess(self, colours, game_id=None):
        return self.post(json.dumps({"guess": colours}).encode(), game_id)

    def show(self, game_id=None):
        return self.api.handle("GET", "/games/%s" % (game_id or self.id), b"")

    def test_health(self):
        self.assertEqual(self.api.handle("GET", "/health?x=1", b""),
                         (200, {"status": "ok"}))

    def test_create(self):
        for body in (b"", b"{}", b"not json"):
            status, view = self.api.handle("POST", "/games", body)
            self.assertEqual(status, 201)
            self.assertEqual(set(view), GAME_KEYS)
            self.assertIsInstance(view["id"], str)
            self.assertNotEqual(view["id"], self.id)
            self.assertEqual(
                (view["status"], view["maxGuesses"], view["guessesLeft"],
                 view["guesses"]), ("in_progress", 8, 8, []))

    def test_guess_and_show(self):
        colours = ["red", "green", "purple", "purple"]
        feedback = {"exact": 1, "partial": 1}
        self.assertEqual(self.guess(colours), (200, {
            "feedback": feedback, "status": "in_progress", "guessesLeft": 7}))
        status, view = self.show()
        self.assertEqual(status, 200)
        self.assertEqual(set(view), GAME_KEYS)
        self.assertEqual(view["guesses"],
                         [{"guess": colours, "feedback": feedback}])

    def assert_finished(self, result, status):
        code, view = result
        self.assertEqual(code, 200)
        self.assertEqual(set(view), GUESS_KEYS | {"secret"})
        self.assertEqual((view["status"], view["secret"]), (status, SECRET))
        code, view = self.show()
        self.assertEqual(code, 200)
        self.assertEqual(set(view), GAME_KEYS | {"secret"})
        self.assertEqual((view["status"], view["secret"]), (status, SECRET))
        self.assertEqual(self.guess(WRONG), GAME_OVER)
        self.assertEqual(self.post(b"not json"), GAME_OVER)

    def test_win(self):
        self.assert_finished(self.guess(SECRET), "won")

    def test_loss(self):
        for _ in range(7):
            self.assertEqual(set(self.guess(WRONG)[1]), GUESS_KEYS)
            self.assertNotIn("secret", self.show()[1])
        self.assert_finished(self.guess(WRONG), "lost")

    def test_unknown_game(self):
        self.assertEqual(self.show("nope"), UNKNOWN_GAME)
        self.assertEqual(self.guess(WRONG, "nope"), UNKNOWN_GAME)
        self.assertEqual(self.post(b"not json", "nope"), UNKNOWN_GAME)

    def test_unreadable_body(self):
        deep = b"[" * 100000 + b"]" * 100000
        utf16 = json.dumps({"guess": WRONG}).encode("utf-16")
        for body in (b"", b"{", b"\xff", utf16, b"[]", b"null", b'"red"', deep):
            with self.subTest(body=body[:20]):
                self.assertEqual(self.post(body), UNREADABLE)
        self.assertEqual(self.show()[1]["guessesLeft"], 8)

    def test_invalid_guess(self):
        count = "Pick exactly 4 colours."
        colour = ("Use only these colours: "
                  "red, blue, green, yellow, orange, purple.")
        cases = ((b"{}", count), (b'{"guess": "red"}', count),
                 (json.dumps({"guess": WRONG[:3]}).encode(), count),
                 (json.dumps({"guess": ["pink"] * 4}).encode(), colour))
        for body, message in cases:
            with self.subTest(body=body):
                self.assertEqual(self.post(body), (400, {"error": message}))
        self.assertEqual(self.show()[1]["guessesLeft"], 8)

    def test_mixed_case_and_extra_keys(self):
        body = b'{"guess": ["RED", "Blue", "gReEn", "purple"], "extra": 1}'
        self.assertEqual(self.post(body)[0], 200)
        self.assertEqual(self.show()[1]["guesses"][0]["guess"],
                         ["red", "blue", "green", "purple"])

    def test_games_are_independent(self):
        other = self.new_game()
        self.guess(SECRET)
        view = self.show(other)[1]
        self.assertEqual((view["status"], view["guesses"]), ("in_progress", []))
        self.assertEqual(self.guess(WRONG, other)[0], 200)
        self.assertEqual(len(self.show()[1]["guesses"]), 1)

    def test_unknown_page(self):
        for path in ("/", "/nope", "/health/", "/games/", "/games/x/",
                     "/games//guesses", "/games/x/guesses/"):
            with self.subTest(path=path):
                self.assertEqual(
                    self.api.handle("GET", path, b""),
                    (404, {"error": "We can't find that page."}))

    def test_wrong_method(self):
        for method, path in (("POST", "/health"), ("GET", "/games"),
                             ("POST", "/games/" + self.id),
                             ("GET", "/games/%s/guesses" % self.id)):
            with self.subTest(method=method, path=path):
                self.assertEqual(
                    self.api.handle(method, path, b""),
                    (405, {"error": "You can't do that here."}))

    def test_parallel_guesses(self):
        count = 50
        barrier = threading.Barrier(count)
        codes = []

        def play():
            barrier.wait()
            codes.append(self.guess(WRONG)[0])

        threads = [threading.Thread(target=play) for _ in range(count)]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join()
        self.assertEqual(sorted(codes), [200] * 8 + [409] * (count - 8))
        self.assertEqual(len(self.show()[1]["guesses"]), 8)


if __name__ == "__main__":
    unittest.main()
