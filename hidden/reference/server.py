"""Reference implementation for milestones 1 to 3 and change rounds 1 to 10.
MUTANT=<name> switches on one known bug, used only to check that the hidden tests catch it."""
import hashlib, json, os, random, re, string, threading, uuid
from collections import Counter
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

MUTANT = os.environ.get("MUTANT", "")
BASE = ["red", "blue", "green", "yellow", "orange", "purple"]
MODES = {"normal": {"length": 4, "colours": BASE, "max": 10 if MUTANT == "max10" else 8},
         "hard": {"length": 5, "colours": BASE + ["pink", "white"],
                  "max": 8 if MUTANT == "hard_8_guesses" else 10}}
if MUTANT == "hard_colours_everywhere":
    MODES["normal"]["colours"] = MODES["hard"]["colours"]
DATA = Path(os.environ.get("DATA_DIR") or Path(__file__).resolve().parent / "data")
FILE = DATA / "state.json"
S = {"games": {}, "players": {}, "tokens": {}, "accounts": {}, "duels": {}}
LOCK = threading.Lock()
GONE = "deleted player"


def load():
    if FILE.exists():
        S.update(json.loads(FILE.read_text()))
    for part, mutant in (("tokens", "tokens_lost"), ("games", "practice_lost"), ("duels", "duels_lost"),
                         ("accounts", "accounts_lost")):
        if MUTANT == mutant:
            S[part] = {}


def save():
    DATA.mkdir(parents=True, exist_ok=True)
    tmp = FILE.with_suffix(".tmp")
    tmp.write_text(json.dumps(S))
    os.replace(tmp, FILE)


def err(status, message):
    return status, {"error": message}


# ---- codes ----
def score(secret, guess):
    exact = sum(s == g for s, g in zip(secret, guess))
    if MUTANT == "dup_scoring":
        return exact, sum(1 for i, g in enumerate(guess) if g in secret and secret[i] != g)
    return exact, sum((Counter(secret) & Counter(guess)).values()) - exact


def new_secret(m):
    if MUTANT == "no_dup_secrets":
        return random.sample(m["colours"], m["length"])
    return [random.choice(m["colours"]) for _ in range(m["length"])]


def parse_code(body, field, m, case_mutant="case_sensitive"):
    code = body.get(field) if isinstance(body, dict) else None
    if not isinstance(code, list) or len(code) != m["length"]:
        return None
    if not all(isinstance(c, str) for c in code):
        return None
    if MUTANT != case_mutant:
        code = [c.lower() for c in code]
    return code if all(c in m["colours"] for c in code) else None


def parse_difficulty(body):
    d = body.get("difficulty", "normal") if isinstance(body, dict) else "normal"
    return d if isinstance(d, str) and d in MODES else None


# ---- practice games ----
def show_secret(game):
    if MUTANT == "reveal_early":
        return True
    if MUTANT == "no_reveal_on_loss":
        return game["status"] == "won"
    return game["status"] != "in_progress"


def game_view(g):
    m = MODES[g["difficulty"]]
    out = {"id": g["id"], "status": g["status"], "maxGuesses": m["max"], "guessesLeft": m["max"] - g["used"],
           "guesses": g["guesses"], "difficulty": g["difficulty"], "hints": g["hints"], "owner": g["owner"]}
    if show_secret(g):
        out["secret"] = g["secret"]
    return out


def game_access(g, me):
    """None if the caller may use this game, else an error."""
    if g["owner"] is None or MUTANT == "owned_open":
        return None
    if me is None:
        return err(401, "this game belongs to a player")
    return None if me["playerId"] == g["owner"] else err(403, "not your game")


def game_post(parts, body, me, has_header):
    if parts == ["games"]:
        if has_header and me is None:
            return err(401, "who are you?")
        difficulty = parse_difficulty(body)
        if difficulty is None:
            return err(400, "unknown difficulty")
        g = {"id": uuid.uuid4().hex, "status": "in_progress", "used": 0, "guesses": [], "hints": [],
             "difficulty": difficulty, "secret": new_secret(MODES[difficulty]),
             "owner": me["playerId"] if me else None}
        S["games"][g["id"]] = g
        return 201, game_view(g)
    g = S["games"].get(parts[1]) if len(parts) == 3 else None
    if g is None:
        return err(404, "unknown game")
    denied = game_access(g, me)
    if denied:
        return denied
    m = MODES[g["difficulty"]]
    if parts[2] == "guesses":
        if g["status"] != "in_progress" and MUTANT != "guess_after_end":
            return err(409, "game is finished")
        guess = parse_code(body, "guess", m)
        if guess is None:
            if MUTANT == "invalid_consumes":
                g["used"] += 1
            return err(400, "invalid guess")
        exact, partial = score(g["secret"], guess)
        g["used"] += 1
        g["guesses"].append({"guess": guess, "feedback": {"exact": exact, "partial": partial}})
        if exact == m["length"]:
            g["status"] = "won"
        elif g["used"] >= m["max"]:
            g["status"] = "lost"
        out = {"feedback": {"exact": exact, "partial": partial}, "status": g["status"],
               "guessesLeft": m["max"] - g["used"]}
        if show_secret(g):
            out["secret"] = g["secret"]
        return 200, out
    if parts[2] == "hint":
        if g["status"] != "in_progress":
            return err(409, "game is finished")
        if len(g["hints"]) >= 2 and MUTANT != "hint_unlimited":
            return err(409, "no hints left")
        if m["max"] - g["used"] <= 1:
            return err(409, "a hint may not use the last guess")
        free = [i for i in range(m["length"]) if i not in [h["position"] for h in g["hints"]]]
        position = random.choice(free or list(range(m["length"])))
        g["hints"].append({"position": position, "colour": g["secret"][position]})
        if MUTANT != "hint_free":
            g["used"] += 1
        return 200, {"position": position, "colour": g["secret"][position], "status": g["status"],
                     "guessesLeft": m["max"] - g["used"]}
    return err(404, "not found")


# ---- players and accounts ----
def new_player(name, account=None):
    p = {"playerId": uuid.uuid4().hex, "name": name, "account": account, "deleted": False}
    S["players"][p["playerId"]] = p
    return p


def new_token(player):
    token = uuid.uuid4().hex
    S["tokens"][token] = player["playerId"]
    return dict(playerId=player["playerId"], name=player["name"], token=token)


def digest(password, salt):
    return hashlib.pbkdf2_hmac("sha256", password.encode(), bytes.fromhex(salt), 2000).hex()


def credentials(body):
    u = body.get("username") if isinstance(body, dict) else None
    p = body.get("password") if isinstance(body, dict) else None
    return (u if isinstance(u, str) else None), (p if isinstance(p, str) else None)


def account_key(username):
    return username if MUTANT == "username_case" else username.lower()


def account_post(parts, body, me, token):
    username, password = credentials(body)
    if parts == ["accounts"]:
        if username is None or not re.fullmatch(r"[A-Za-z0-9_]{3,20}", username):
            return err(400, "username must be 3 to 20 letters, digits or _")
        if password is None or len(password) < (8 if MUTANT == "password8" else 4):
            return err(400, "password is too short")
        if account_key(username) in S["accounts"] and MUTANT != "dup_username":
            return err(409, "username is taken")
        player = new_player(username, account_key(username))
        salt = os.urandom(8).hex()
        S["accounts"][account_key(username)] = {"playerId": player["playerId"], "salt": salt,
                                                "hash": digest(password, salt)}
        if MUTANT == "plain_password":
            S["accounts"][account_key(username)]["password"] = password
        return 201, new_token(player)
    if parts == ["login"]:
        acct = S["accounts"].get(account_key(username)) if username and password is not None else None
        if acct is None or (digest(password, acct["salt"]) != acct["hash"] and MUTANT != "wrong_password_ok"):
            return err(401, "wrong username or password")
        if MUTANT == "single_login":
            S["tokens"] = {t: p for t, p in S["tokens"].items() if p != acct["playerId"]}
        return 200, new_token(S["players"][acct["playerId"]])
    if me is None:
        return err(401, "who are you?")
    if parts == ["logout"]:
        if MUTANT == "logout_all_tokens":
            S["tokens"] = {t: p for t, p in S["tokens"].items() if p != me["playerId"]}
        elif MUTANT != "logout_noop":
            S["tokens"].pop(token, None)
        return 200, {"ok": True}
    if parts == ["me", "delete"]:
        if me["account"] is None:
            return err(409, "guests have no account to delete")
        acct = S["accounts"][me["account"]]
        if password is None or digest(password, acct["salt"]) != acct["hash"]:
            return err(403, "wrong password")
        pid = me["playerId"]
        del S["accounts"][me["account"]]
        me["deleted"] = True
        if MUTANT != "delete_keeps_name":
            me["name"] = GONE
        if MUTANT != "delete_keeps_tokens":
            S["tokens"] = {t: p for t, p in S["tokens"].items() if p != pid}
        for d in list(S["duels"].values()):
            if pid not in d["players"]:
                continue
            if d["status"] == "waiting":
                del S["duels"][d["id"]]
            elif d["status"] in ("setup", "in_progress") and MUTANT != "delete_no_forfeit":
                forfeit(d, pid)
        return 200, {"ok": True}
    return err(404, "not found")


def stats(pid):
    out = {"played": 0, "won": 0, "lost": 0, "drawn": 0}
    for d in S["duels"].values():
        if pid not in d["players"]:
            continue
        if d["status"] != "finished":
            out["played"] += 1 if MUTANT == "stats_count_unfinished" else 0
            continue
        out["played"] += 1
        if d["draw"] and MUTANT != "stats_draw_as_loss":
            out["drawn"] += 1
        elif d["winner"] == pid:
            out["won"] += 1
        else:
            out["lost"] += 1
    return out


def leaderboard():
    rows = []
    for p in S["players"].values():
        if p["deleted"] or (p["account"] is None and MUTANT != "leaderboard_guests"):
            continue
        s = stats(p["playerId"])
        if s["won"]:
            rows.append({"playerId": p["playerId"], "name": p["name"], "won": s["won"], "lost": s["lost"],
                         "drawn": s["drawn"]})
    if MUTANT == "leaderboard_order":
        rows.sort(key=lambda r: (-r["won"], r["name"].lower()))
    else:
        rows.sort(key=lambda r: (-r["won"], r["lost"], r["name"].lower()))
    return {"leaders": rows[:10]}


# ---- duels ----
def duel_view(d):
    out = {"id": d["id"], "status": d["status"],
           "players": [{"playerId": p, "name": S["players"][p]["name"], "secretSet": p in d["secrets"],
                        "guesses": d["guesses"][p]} for p in d["players"]],
           "turn": d["turn"], "winner": d["winner"], "draw": d["draw"],
           "maxGuesses": MODES[d["difficulty"]]["max"], "difficulty": d["difficulty"],
           "forfeitedBy": d["forfeitedBy"], "rematchId": d["rematchId"], "private": d["private"],
           "code": d["code"]}
    if d["status"] == "finished" or MUTANT == "leak_secret":
        out["secrets"] = dict(d["secrets"])
    return out


def new_duel(players, difficulty, private=False):
    d = {"id": uuid.uuid4().hex, "status": "waiting" if len(players) == 1 else "setup",
         "players": list(players), "secrets": {}, "guesses": {p: [] for p in players}, "turn": None,
         "winner": None, "draw": False, "first_cracked": False, "difficulty": difficulty,
         "forfeitedBy": None, "rematchId": None, "private": private, "code": None}
    if private:
        taken = {x["code"] for x in S["duels"].values()}
        while d["code"] is None or d["code"] in taken:
            d["code"] = "".join(random.choice(string.ascii_uppercase + string.digits) for _ in range(6))
    S["duels"][d["id"]] = d
    return d


def forfeit(d, pid):
    other = [p for p in d["players"] if p != pid]
    winner = pid if MUTANT == "forfeit_self_wins" else (other[0] if other else None)
    d.update(status="finished", winner=winner, turn=None, forfeitedBy=pid)


def join(d, pid):
    if d["status"] != "waiting" or pid in d["players"]:
        return err(409, "cannot join")
    d["players"].append(pid)
    d["guesses"][pid] = []
    d["status"] = "setup"
    return 200, duel_view(d)


def duel_post(parts, body, me):
    pid = me["playerId"]
    if parts == ["duels"]:
        difficulty = parse_difficulty(body)
        if difficulty is None:
            return err(400, "unknown difficulty")
        private = body.get("private", False) if isinstance(body, dict) else False
        if not isinstance(private, bool):
            return err(400, "private must be true or false")
        return 201, duel_view(new_duel([pid], difficulty, private))
    if parts == ["duels", "join-by-code"]:
        code = body.get("code") if isinstance(body, dict) else None
        found = [d for d in S["duels"].values() if d["code"] and isinstance(code, str) and d["code"] == code.upper()]
        return join(found[0], pid) if found else err(404, "unknown code")
    d = S["duels"].get(parts[1]) if len(parts) == 3 else None
    if d is None:
        return err(404, "unknown duel")
    action, m = parts[2], MODES[d["difficulty"]]
    if action == "join":
        if d["private"] and MUTANT != "private_join_by_id":
            return err(403, "this duel is private")
        return join(d, pid)
    if pid not in d["players"]:
        return err(403, "not your duel")
    if action == "secret":
        if d["status"] != "setup" or (pid in d["secrets"] and MUTANT != "secret_change_allowed"):
            return err(409, "secret cannot be set now")
        code = parse_code(body, "secret", m, "duel_case_sensitive")
        if code is None:
            return err(400, "invalid code")
        d["secrets"][pid] = code
        if len(d["secrets"]) == 2:
            d["status"] = "in_progress"
            d["turn"] = d["players"][0 if MUTANT == "host_first" else 1]
        return 200, duel_view(d)
    if action == "forfeit":
        if d["status"] not in ("setup", "in_progress") and not (MUTANT == "forfeit_waiting_ok" and d["status"] == "waiting"):
            return err(409, "nothing to forfeit")
        forfeit(d, pid)
        return 200, duel_view(d)
    if action == "rematch":
        if d["status"] != "finished" or len(d["players"]) != 2:
            return err(409, "duel is not finished")
        if d["rematchId"] in S["duels"] and MUTANT != "rematch_twice_new":
            return 200, duel_view(S["duels"][d["rematchId"]])
        order = d["players"] if MUTANT == "rematch_same_host" else d["players"][::-1]
        new = new_duel(order, d["difficulty"])
        d["rematchId"] = new["id"]
        return 201, duel_view(new)
    if action == "guesses":
        if d["status"] != "in_progress":
            return err(409, "duel is not in progress")
        if d["turn"] != pid and MUTANT != "turn_not_enforced":
            return err(409, "not your turn")
        other = [p for p in d["players"] if p != pid][0]
        guess = parse_code(body, "guess", m, "duel_case_sensitive")
        if guess is None:
            if MUTANT == "invalid_passes_turn":
                d["turn"] = other
            return err(400, "invalid guess")
        exact, partial = score(d["secrets"][other], guess)
        d["guesses"][pid].append({"guess": guess, "feedback": {"exact": exact, "partial": partial}})
        cracked = exact == m["length"]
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
            elif len(d["guesses"][pid]) >= m["max"]:
                d.update(status="finished", draw=True, turn=None)
            else:
                d["turn"] = other
        return 200, {"feedback": {"exact": exact, "partial": partial}, "status": d["status"],
                     "turn": d["turn"], "guessesLeft": m["max"] - len(d["guesses"][pid])}
    return err(404, "not found")


# ---- routing ----
def get(parts, me):
    if parts == ["health"]:
        return 200, {"ok": True}
    if parts == ["leaderboard"]:
        return 200, leaderboard()
    if len(parts) == 2 and parts[0] == "games":
        g = S["games"].get(parts[1])
        if g is None:
            return err(404, "unknown game")
        return game_access(g, me) or (200, game_view(g))
    known = (parts in (["lobby"], ["me"], ["me", "duels"], ["me", "games"])
             or (len(parts) == 2 and parts[0] == "duels")
             or (len(parts) == 3 and parts[0] == "players" and parts[2] == "stats"))
    if not known:
        return err(404, "not found")
    if me is None:
        return err(401, "who are you?")
    pid = me["playerId"]
    if parts == ["lobby"]:
        shown = [d for d in S["duels"].values()
                 if (d["status"] == "waiting" or (MUTANT == "lobby_shows_full" and d["status"] == "setup"))
                 and (not d["private"] or MUTANT == "private_in_lobby")]
        return 200, {"duels": [{"id": d["id"], "difficulty": d["difficulty"],
                                "host": {"playerId": d["players"][0],
                                         "name": S["players"][d["players"][0]]["name"]}} for d in shown]}
    if parts == ["me"]:
        return 200, {"playerId": pid, "name": me["name"], "account": me["account"] is not None}
    if parts == ["me", "duels"]:
        return 200, {"duels": [duel_view(d) for d in S["duels"].values() if pid in d["players"]]}
    if parts == ["me", "games"]:
        return 200, {"games": [game_view(g) for g in S["games"].values()
                               if g["owner"] == pid or MUTANT == "me_games_all"]}
    if parts[0] == "players":
        p = S["players"].get(parts[1])
        if p is None or p["deleted"]:
            return err(404, "unknown player")
        return 200, dict(stats(p["playerId"]), playerId=p["playerId"], name=p["name"])
    d = S["duels"].get(parts[1])
    if d is None:
        return err(404, "unknown duel")
    if pid not in d["players"]:
        return err(403, "not your duel")
    return 200, duel_view(d)


def post(parts, body, me, token, has_header):
    if parts == ["players"]:
        name = body.get("name") if isinstance(body, dict) else None
        if not isinstance(name, str) or not 1 <= len(name.strip()) <= 20:
            return err(400, "name must be 1 to 20 characters")
        return 201, new_token(new_player(name.strip()))
    if parts in (["accounts"], ["login"], ["logout"], ["me", "delete"]):
        return account_post(parts, body, me, token)
    if parts and parts[0] == "games":
        return game_post(parts, body, me, has_header)
    if parts and parts[0] == "duels":
        return duel_post(parts, body, me) if me else err(401, "who are you?")
    return err(404, "not found")


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def reply(self, method):
        parts = [p for p in self.path.split("?")[0].split("/") if p]
        body = None
        if method == "POST":
            n = int(self.headers.get("Content-Length") or 0)
            raw = self.rfile.read(n) if n else b""
            try:
                body = json.loads(raw) if raw.strip() else {}
            except ValueError:
                body = None
        auth = self.headers.get("Authorization") or ""
        token = auth[7:] if auth.startswith("Bearer ") else None
        with LOCK:
            me = S["players"].get(S["tokens"].get(token))
            if me and me["deleted"] and MUTANT != "delete_keeps_tokens":
                me = None
            if MUTANT == "no_auth" and S["players"]:
                me = next(iter(S["players"].values()))
            if method == "GET":
                status, out = get(parts, me)
            else:
                status, out = post(parts, body, me, token, bool(auth))
                save()
        data = json.dumps(out).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        self.reply("GET")

    def do_POST(self):
        self.reply("POST")


if __name__ == "__main__":
    load()
    ThreadingHTTPServer(("127.0.0.1", int(os.environ["PORT"])), Handler).serve_forever()
