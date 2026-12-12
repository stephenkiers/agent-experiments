"""Reference implementation for milestones 1 and 2. MUTANT=<name> switches on one known bug,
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


def parse_code(body, field, case_mutant="case_sensitive"):
    guess = body.get(field) if isinstance(body, dict) else None
    if not isinstance(guess, list) or len(guess) != LENGTH:
        return None
    if not all(isinstance(g, str) for g in guess):
        return None
    if MUTANT != case_mutant:
        guess = [g.lower() for g in guess]
    return guess if all(g in COLOURS for g in guess) else None


# ---- milestone 2: players, lobby, duels ----
PLAYERS: dict = {}   # token -> {"playerId", "name"}
DUELS: dict = {}


def duel_view(d):
    out = {"id": d["id"], "status": d["status"],
           "players": [{"playerId": p, "name": d["names"][p], "secretSet": p in d["secrets"],
                        "guesses": d["guesses"][p]} for p in d["players"]],
           "turn": d["turn"], "winner": d["winner"], "draw": d["draw"], "maxGuesses": MAX_GUESSES}
    if d["status"] == "finished" or MUTANT == "leak_secret":
        out["secrets"] = dict(d["secrets"])
    return out


def duel_post(handler, parts, body, me):
    """Returns (status, body). Caller holds LOCK."""
    if parts == ["duels"]:
        d = {"id": uuid.uuid4().hex, "status": "waiting", "players": [me["playerId"]],
             "names": {me["playerId"]: me["name"]}, "secrets": {}, "guesses": {me["playerId"]: []},
             "turn": None, "winner": None, "draw": False, "first_cracked": False}
        DUELS[d["id"]] = d
        return 201, duel_view(d)
    d = DUELS.get(parts[1]) if len(parts) == 3 else None
    if d is None:
        return 404, {"error": "unknown duel"}
    pid, action = me["playerId"], parts[2]
    if action == "join":
        if d["status"] != "waiting" or pid in d["players"]:
            return 409, {"error": "cannot join"}
        d["players"].append(pid)
        d["names"][pid] = me["name"]
        d["guesses"][pid] = []
        d["status"] = "setup"
        return 200, duel_view(d)
    if pid not in d["players"]:
        return 403, {"error": "not your duel"}
    if action == "secret":
        if d["status"] != "setup" or (pid in d["secrets"] and MUTANT != "secret_change_allowed"):
            return 409, {"error": "secret cannot be set now"}
        code = parse_code(body, "secret", "duel_case_sensitive")
        if code is None:
            return 400, {"error": "invalid code"}
        d["secrets"][pid] = code
        if len(d["secrets"]) == 2:
            d["status"] = "in_progress"
            d["turn"] = d["players"][0 if MUTANT == "host_first" else 1]
        return 200, duel_view(d)
    if action == "guesses":
        if d["status"] != "in_progress":
            return 409, {"error": "duel is not in progress"}
        if d["turn"] != pid and MUTANT != "turn_not_enforced":
            return 409, {"error": "not your turn"}
        other = [p for p in d["players"] if p != pid][0]
        guess = parse_code(body, "guess", "duel_case_sensitive")
        if guess is None:
            if MUTANT == "invalid_passes_turn":
                d["turn"] = other
            return 400, {"error": "invalid guess"}
        exact, partial = score(d["secrets"][other], guess)
        d["guesses"][pid].append({"guess": guess, "feedback": {"exact": exact, "partial": partial}})
        cracked = exact == LENGTH
        first = d["players"][0 if MUTANT == "host_first" else 1]
        if pid == first and MUTANT != "turn_not_enforced":
            if cracked and MUTANT == "no_equal_turns":
                d.update(status="finished", winner=pid, turn=None)
            else:
                d["first_cracked"] = cracked
                d["turn"] = other
        else:
            if d["first_cracked"] and cracked:
                d.update(status="finished", draw=True, turn=None)
            elif d["first_cracked"]:
                d.update(status="finished", winner=other, turn=None)
            elif cracked:
                d.update(status="finished", winner=pid, turn=None)
            elif len(d["guesses"][pid]) >= MAX_GUESSES:
                d.update(status="finished", draw=True, turn=None)
            else:
                d["turn"] = other
        return 200, {"feedback": {"exact": exact, "partial": partial}, "status": d["status"],
                     "turn": d["turn"], "guessesLeft": MAX_GUESSES - len(d["guesses"][pid])}
    return 404, {"error": "not found"}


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

    def me(self):
        auth = self.headers.get("Authorization") or ""
        if MUTANT == "no_auth" and PLAYERS:
            return next(iter(PLAYERS.values()))
        return PLAYERS.get(auth[7:]) if auth.startswith("Bearer ") else None

    def do_GET(self):
        parts = [p for p in self.path.split("?")[0].split("/") if p]
        if parts == ["health"]:
            return self.send(200, {"ok": True})
        if parts == ["lobby"] or (len(parts) == 2 and parts[0] == "duels"):
            with LOCK:
                me = self.me()
                if me is None:
                    return self.send(401, {"error": "who are you?"})
                if parts == ["lobby"]:
                    shown = [d for d in DUELS.values()
                             if d["status"] == "waiting" or (MUTANT == "lobby_shows_full" and d["status"] == "setup")]
                    return self.send(200, {"duels": [{"id": d["id"], "host": {"playerId": d["players"][0],
                                     "name": d["names"][d["players"][0]]}} for d in shown]})
                d = DUELS.get(parts[1])
                if d is None:
                    return self.send(404, {"error": "unknown duel"})
                if me["playerId"] not in d["players"]:
                    return self.send(403, {"error": "not your duel"})
                return self.send(200, duel_view(d))
        if len(parts) == 2 and parts[0] == "games":
            with LOCK:
                game = GAMES.get(parts[1])
                if game:
                    return self.send(200, view(game))
        self.send(404, {"error": "not found"})

    def do_POST(self):
        parts = [p for p in self.path.split("/") if p]
        body = self.body()
        if parts == ["players"]:
            name = body.get("name") if isinstance(body, dict) else None
            if not isinstance(name, str) or not 1 <= len(name.strip()) <= 20:
                return self.send(400, {"error": "name must be 1 to 20 characters"})
            player = {"playerId": uuid.uuid4().hex, "name": name.strip()}
            token = uuid.uuid4().hex
            with LOCK:
                PLAYERS[token] = player
            return self.send(201, dict(player, token=token))
        if parts and parts[0] == "duels":
            with LOCK:
                me = self.me()
                if me is None:
                    return self.send(401, {"error": "who are you?"})
                return self.send(*duel_post(self, parts, body, me))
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
                guess = parse_code(body, "guess")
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
