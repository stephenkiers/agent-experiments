"""Shared helpers for the hidden tests from milestone 3 on. Never shown to an agent under test.

The scorer (harness/score.py) sets URL and the restart hook. A restart stops the server without
warning (SIGKILL) and starts it again on the same saved data; the address changes, so every call
reads URL afresh."""
import json, os, random, string, urllib.error, urllib.request
from collections import Counter

URL = os.environ.get("BENCH_URL", "").rstrip("/")
BUILD_DIR = None        # the folder the server runs in (a throwaway copy of the build)
_restart = None         # set by the scorer: _restart(fresh=False)

A = ["red", "blue", "green", "yellow"]
B = ["purple", "orange", "purple", "red"]
MISS = ["green", "green", "blue", "blue"]            # cracks neither A nor B
HA = ["red", "blue", "green", "yellow", "pink"]       # hard-mode codes
HB = ["white", "orange", "white", "red", "red"]
HMISS = ["green", "green", "blue", "blue", "blue"]
NORMAL = ["red", "blue", "green", "yellow", "orange", "purple"]
HARD = NORMAL + ["pink", "white"]


def restart(fresh=False):
    if _restart is None:
        raise RuntimeError("this test needs the scorer's restart hook")
    _restart(fresh)


def call(method, path, body=None, token=None):
    headers = {"Content-Type": "application/json"}
    if token:
        headers["Authorization"] = "Bearer " + token
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(URL + path, data=data, method=method, headers=headers)
    try:
        with urllib.request.urlopen(req, timeout=10) as r:
            text = r.read().decode()
            return r.status, (json.loads(text) if text.strip() else None)
    except urllib.error.HTTPError as e:
        text = e.read().decode()
        try:
            return e.code, json.loads(text)
        except ValueError:
            return e.code, None


def ref_score(secret, guess):
    exact = sum(s == g for s, g in zip(secret, guess))
    return exact, sum((Counter(secret) & Counter(guess)).values()) - exact


def uname(prefix="u"):
    """A username nobody has used: letters and digits, at most 20 characters."""
    return prefix + "".join(random.choice(string.ascii_lowercase + string.digits) for _ in range(12))


class P:
    """A guest player."""
    def __init__(self, name="Ada"):
        status, body = call("POST", "/players", {"name": name})
        assert status == 201, f"POST /players gave {status}"
        self.id, self.token, self.name, self.secret = body["playerId"], body["token"], body["name"], None

    def post(self, path, body=None):
        return call("POST", path, body if body is not None else {}, self.token)

    def get(self, path):
        return call("GET", path, None, self.token)


class Acct(P):
    """A player with an account."""
    def __init__(self, username=None, password="pass1234"):
        self.username, self.password, self.secret = username or uname(), password, None
        status, body = call("POST", "/accounts", {"username": self.username, "password": password})
        assert status == 201, f"POST /accounts gave {status}"
        self.id, self.token, self.name = body["playerId"], body["token"], body["name"]

    def login(self):
        """Log in again and use the new token from here on."""
        status, body = call("POST", "/login", {"username": self.username, "password": self.password})
        assert status == 200, f"POST /login gave {status}"
        assert body["playerId"] == self.id, "login gave a different playerId"
        self.token = body["token"]
        return self


class Duel:
    """A duel taken as far as `stage`: waiting, setup or in_progress."""
    def __init__(self, stage="in_progress", host=None, joiner=None, options=None, secrets=(A, B)):
        self.host, self.joiner = host or P("Ada"), joiner or P("Grace")
        status, state = self.host.post("/duels", options or {})
        assert status == 201, f"POST /duels gave {status}"
        self.adopt(state["id"], stage, secrets)

    def adopt(self, duel_id, stage, secrets=(A, B)):
        self.id, self.path = duel_id, f"/duels/{duel_id}"
        if stage == "waiting":
            return self
        if self.state()["status"] == "waiting":
            status, _ = self.joiner.post(self.path + "/join")
            assert status == 200, f"join gave {status}"
        if stage == "setup":
            return self
        for p, secret in ((self.host, secrets[0]), (self.joiner, secrets[1])):
            status, _ = p.post(self.path + "/secret", {"secret": secret})
            assert status == 200, f"setting a secret gave {status}"
            p.secret = list(secret)
        self.order()
        return self

    def order(self):
        turn = self.state()["turn"]
        assert turn in (self.host.id, self.joiner.id), f"turn is {turn!r}"
        self.first, self.second = ((self.host, self.joiner) if turn == self.host.id
                                   else (self.joiner, self.host))

    def state(self, who=None):
        status, state = (who or self.host).get(self.path)
        assert status == 200, f"GET duel gave {status}"
        return state

    def guess(self, who, pegs):
        return who.post(self.path + "/guesses", {"guess": pegs})

    def other(self, who):
        return self.joiner if who is self.host else self.host

    def win(self, winner, miss=MISS):
        """Play to the end so that `winner` wins: the loser never cracks the code."""
        loser = self.other(winner)
        if self.first is winner:
            assert self.guess(winner, loser.secret)[0] == 200
            status, body = self.guess(loser, miss)
        else:
            assert self.guess(loser, miss)[0] == 200
            status, body = self.guess(winner, loser.secret)
        assert status == 200 and body["status"] == "finished", f"duel did not finish: {status} {body}"
        return self

    def draw(self):
        assert self.guess(self.first, self.second.secret)[0] == 200
        status, body = self.guess(self.second, self.first.secret)
        assert status == 200 and body["status"] == "finished", f"duel did not finish: {status} {body}"
        return self


def beat(winner, loser=None):
    """`winner` wins one duel against `loser` (a new guest if not given)."""
    return Duel(host=winner, joiner=loser or P("Lin")).win(winner)
