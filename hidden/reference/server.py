"""Reference implementation for milestone 1. MUTANT=<name> switches on one known bug,
used only to check that the hidden tests catch it."""
import json, os, random, threading, uuid
from collections import Counter
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

COLOURS = ["red", "blue", "green", "yellow", "orange", "purple"]
LENGTH = 4
MUTANT = os.environ.get("MUTANT", "")
MAX_GUESSES = 10 if MUTANT == "max10" else 8
GAMES: dict = {}
LOCK = threading.Lock()


def score(secret, guess):
    exact = sum(s == g for s, g in zip(secret, guess))
    if MUTANT == "dup_scoring":
        return exact, sum(1 for i, g in enumerate(guess) if g in secret and secret[i] != g)
    common = sum((Counter(secret) & Counter(guess)).values())
    return exact, common - exact


def new_secret():
    if MUTANT == "no_dup_secrets":
        return random.sample(COLOURS, LENGTH)
    return [random.choice(COLOURS) for _ in range(LENGTH)]


def view(game):
    out = {"id": game["id"], "status": game["status"], "maxGuesses": MAX_GUESSES,
           "guessesLeft": MAX_GUESSES - game["used"], "guesses": game["guesses"]}
    if show_secret(game):
        out["secret"] = game["secret"]
    return out


def show_secret(game):
    if MUTANT == "reveal_early":
        return True
    if MUTANT == "no_reveal_on_loss":
        return game["status"] == "won"
    return game["status"] != "in_progress"


def parse_guess(body):
    guess = body.get("guess") if isinstance(body, dict) else None
    if not isinstance(guess, list) or len(guess) != LENGTH:
        return None
    if not all(isinstance(g, str) for g in guess):
        return None
    if MUTANT != "case_sensitive":
        guess = [g.lower() for g in guess]
    return guess if all(g in COLOURS for g in guess) else None


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def send(self, code, body):
        data = json.dumps(body).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def body(self):
        n = int(self.headers.get("Content-Length") or 0)
        raw = self.rfile.read(n) if n else b""
        try:
            return json.loads(raw) if raw.strip() else {}
        except ValueError:
            return None

    def do_GET(self):
        parts = [p for p in self.path.split("/") if p]
        if parts == ["health"]:
            return self.send(200, {"ok": True})
        if len(parts) == 2 and parts[0] == "games":
            with LOCK:
                game = GAMES.get(parts[1])
                if game:
                    return self.send(200, view(game))
        self.send(404, {"error": "not found"})

    def do_POST(self):
        parts = [p for p in self.path.split("/") if p]
        body = self.body()
        if parts == ["games"]:
            game = {"id": uuid.uuid4().hex, "status": "in_progress", "used": 0,
                    "guesses": [], "secret": new_secret()}
            with LOCK:
                GAMES[game["id"]] = game
                return self.send(201, view(game))
        if len(parts) == 3 and parts[0] == "games" and parts[2] == "guesses":
            with LOCK:
                game = GAMES.get(parts[1])
                if not game:
                    return self.send(404, {"error": "unknown game"})
                if game["status"] != "in_progress" and MUTANT != "guess_after_end":
                    return self.send(409, {"error": "game is finished"})
                guess = parse_guess(body)
                if guess is None:
                    if MUTANT == "invalid_consumes":
                        game["used"] += 1
                    return self.send(400, {"error": "invalid guess"})
                exact, partial = score(game["secret"], guess)
                game["used"] += 1
                game["guesses"].append({"guess": guess, "feedback": {"exact": exact, "partial": partial}})
                if exact == LENGTH:
                    game["status"] = "won"
                elif game["used"] >= MAX_GUESSES:
                    game["status"] = "lost"
                out = {"feedback": {"exact": exact, "partial": partial}, "status": game["status"],
                       "guessesLeft": MAX_GUESSES - game["used"]}
                if show_secret(game):
                    out["secret"] = game["secret"]
                return self.send(200, out)
        self.send(404, {"error": "not found"})


if __name__ == "__main__":
    ThreadingHTTPServer(("127.0.0.1", int(os.environ["PORT"])), Handler).serve_forever()
