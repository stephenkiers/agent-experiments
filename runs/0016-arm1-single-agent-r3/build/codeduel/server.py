"""HTTP layer: routing, JSON and status codes."""

import json
import re
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from .duel import Conflict
from .duel_service import DuelService, NotYourDuel, PrivateDuel, UnknownDuel
from .game import (
    NORMAL,
    GameFinished,
    HintRefused,
    InvalidCode,
    InvalidDifficulty,
    parse_difficulty,
    random_code,
)
from .players import (
    InvalidAccount,
    InvalidName,
    NoAccount,
    Players,
    Unauthorised,
    UnknownPlayer,
    UsernameTaken,
    WrongLogin,
    WrongPassword,
)
from .service import GameService, NotYourGame, UnknownGame
from .store import Store

MAX_BODY_BYTES = 10_000

ROUTES = (
    ("GET", re.compile(r"/health"), "health"),
    ("POST", re.compile(r"/games"), "create_game"),
    ("GET", re.compile(r"/games/([^/]+)"), "get_game"),
    ("POST", re.compile(r"/games/([^/]+)/guesses"), "make_guess"),
    ("POST", re.compile(r"/games/([^/]+)/hint"), "take_hint"),
    ("POST", re.compile(r"/players"), "create_player"),
    ("GET", re.compile(r"/players/([^/]+)/stats"), "get_player_stats"),
    ("GET", re.compile(r"/leaderboard"), "get_leaderboard"),
    ("POST", re.compile(r"/accounts"), "create_account"),
    ("POST", re.compile(r"/login"), "log_in"),
    ("POST", re.compile(r"/logout"), "log_out"),
    ("GET", re.compile(r"/me"), "get_me"),
    ("POST", re.compile(r"/me/delete"), "delete_me"),
    ("GET", re.compile(r"/me/duels"), "get_my_duels"),
    ("GET", re.compile(r"/me/games"), "get_my_games"),
    ("GET", re.compile(r"/lobby"), "get_lobby"),
    ("POST", re.compile(r"/duels"), "create_duel"),
    ("POST", re.compile(r"/duels/join-by-code"), "join_duel_by_code"),
    ("GET", re.compile(r"/duels/([^/]+)"), "get_duel"),
    ("POST", re.compile(r"/duels/([^/]+)/join"), "join_duel"),
    ("POST", re.compile(r"/duels/([^/]+)/secret"), "set_secret"),
    ("POST", re.compile(r"/duels/([^/]+)/guesses"), "make_duel_guess"),
    ("POST", re.compile(r"/duels/([^/]+)/forfeit"), "forfeit_duel"),
    ("POST", re.compile(r"/duels/([^/]+)/rematch"), "rematch_duel"),
)

class InvalidPrivacy(ValueError):
    pass


ERROR_STATUS = {
    InvalidCode: 400,
    InvalidDifficulty: 400,
    InvalidName: 400,
    InvalidAccount: 400,
    InvalidPrivacy: 400,
    Unauthorised: 401,
    WrongLogin: 401,
    NotYourDuel: 403,
    NotYourGame: 403,
    PrivateDuel: 403,
    WrongPassword: 403,
    UnknownGame: 404,
    UnknownDuel: 404,
    UnknownPlayer: 404,
    GameFinished: 409,
    HintRefused: 409,
    Conflict: 409,
    UsernameTaken: 409,
    NoAccount: 409,
}


class Handler(BaseHTTPRequestHandler):
    timeout = 10  # seconds; drops clients that stall

    def do_GET(self):
        self._dispatch()

    def do_POST(self):
        self._dispatch()

    def _dispatch(self):
        body = self._read_body()
        if body is None:
            return
        path = self.path.split("?", 1)[0]
        for method, pattern, name in ROUTES:
            match = pattern.fullmatch(path)
            if match and method == self.command:
                try:
                    getattr(self, name)(body, *match.groups())
                except tuple(ERROR_STATUS) as error:
                    self._send(ERROR_STATUS[type(error)], {"error": str(error)})
                return
        self._send(404, {"error": "There is nothing here."})

    def health(self, body):
        self._send(200, {"status": "ok"})

    def create_game(self, body):
        # No header means an anonymous game; a header must hold a valid token.
        sent = self.headers.get("Authorization") is not None
        owner = self._player().id if sent else None
        self._send(201, self.server.games.create(self._rules(body), owner))

    def get_game(self, body, game_id):
        self._send(200, self.server.games.get(game_id, self._caller()))

    def make_guess(self, body, game_id):
        # A missing or malformed guess is left to the rules to reject, so that
        # unknown (404) and finished (409) games are reported first.
        guess = self._field(body, "guess")
        self._send(200, self.server.games.guess(game_id, guess, self._caller()))

    def take_hint(self, body, game_id):
        self._send(200, self.server.games.hint(game_id, self._caller()))

    def create_player(self, body):
        self._send(201, self.server.players.create_guest(self._field(body, "name")))

    def get_player_stats(self, body, player_id):
        self._player()
        self._send(200, self.server.duels.stats(player_id))

    def get_leaderboard(self, body):
        self._send(200, self.server.duels.leaderboard())

    def create_account(self, body):
        username = self._field(body, "username")
        password = self._field(body, "password")
        self._send(201, self.server.players.create_account(username, password))

    def log_in(self, body):
        username = self._field(body, "username")
        password = self._field(body, "password")
        self._send(200, self.server.players.log_in(username, password))

    def log_out(self, body):
        self.server.players.log_out(self._token())
        self._send(200, {"ok": True})

    def get_me(self, body):
        player = self._player()
        me = {"playerId": player.id, "name": player.name, "account": player.account}
        self._send(200, me)

    def delete_me(self, body):
        player = self._player()
        self.server.players.check_password(player, self._field(body, "password"))
        self.server.duels.delete_player(player)
        self._send(200, {"ok": True})

    def get_my_duels(self, body):
        self._send(200, self.server.duels.mine(self._player()))

    def get_my_games(self, body):
        self._send(200, self.server.games.owned_by(self._player().id))

    def get_lobby(self, body):
        self._player()
        self._send(200, self.server.duels.lobby())

    def create_duel(self, body):
        player = self._player()
        rules = self._rules(body)
        private = self._field(body, "private", False)
        if not isinstance(private, bool):
            raise InvalidPrivacy("Private must be true or false.")
        self._send(201, self.server.duels.create(player, rules, private))

    def join_duel_by_code(self, body):
        player = self._player()
        code = self._field(body, "code")
        self._send(200, self.server.duels.join_by_code(code, player))

    def get_duel(self, body, duel_id):
        self._send(200, self.server.duels.get(duel_id, self._player()))

    def join_duel(self, body, duel_id):
        self._send(200, self.server.duels.join(duel_id, self._player()))

    def set_secret(self, body, duel_id):
        player = self._player()
        secret = self._field(body, "secret")
        self._send(200, self.server.duels.set_secret(duel_id, player, secret))

    def make_duel_guess(self, body, duel_id):
        player = self._player()
        guess = self._field(body, "guess")
        self._send(200, self.server.duels.guess(duel_id, player, guess))

    def forfeit_duel(self, body, duel_id):
        self._send(200, self.server.duels.forfeit(duel_id, self._player()))

    def rematch_duel(self, body, duel_id):
        created, state = self.server.duels.rematch(duel_id, self._player())
        self._send(201 if created else 200, state)

    def _player(self):
        """Return the caller, or raise Unauthorised."""
        return self.server.players.find(self._token())

    def _caller(self):
        """Return the caller's player id, or None without a valid token."""
        try:
            return self._player().id
        except Unauthorised:
            return None

    def _token(self):
        """Return the bearer token sent, or "" if there is none."""
        scheme, _, token = self.headers.get("Authorization", "").partition(" ")
        return token.strip() if scheme.lower() == "bearer" else ""

    def _rules(self, body):
        """Return the Rules the body asks for, or raise InvalidDifficulty."""
        return parse_difficulty(self._field(body, "difficulty", NORMAL.difficulty))

    @staticmethod
    def _field(body, name, default=None):
        """Return one field of a JSON object body, or default if it is not there."""
        try:
            data = json.loads(body)
        except (ValueError, RecursionError):
            return default
        return data.get(name, default) if isinstance(data, dict) else default

    def _read_body(self):
        """Return the request body, or None after replying that it is unusable."""
        try:
            length = int(self.headers.get("Content-Length") or 0)
        except ValueError:
            length = -1
        if not 0 <= length <= MAX_BODY_BYTES:
            self._send(400, {"error": "That message is too big or broken."})
            return None
        return self.rfile.read(length)

    def _send(self, status, body):
        payload = json.dumps(body).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(payload)))
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(payload)

    def send_error(self, code, message=None, explain=None):
        # Keeps the standard library's own errors (e.g. unknown method) in JSON.
        self._send(code, {"error": message or self.responses[code][0]})


class Server(ThreadingHTTPServer):
    request_queue_size = 128

    def __init__(self, address, store, make_secret):
        self.store = store
        self.games = GameService(store, make_secret)
        self.players = Players(store)
        self.duels = DuelService(store, self.players)
        super().__init__(address, Handler)

    def server_close(self):
        super().server_close()
        self.store.close()


def create_server(host, port, data_dir=None, make_secret=random_code):
    return Server((host, port), Store(data_dir), make_secret)
