"""HTTP layer for Code Duel. Routes JSON requests to the practice, player and duel stores."""

import json
import re
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from .duels import DuelStore
from .errors import ApiError, BadRequest
from .game import GameStore
from .players import PlayerStore

GAME_PATH = re.compile(r"^/games/([^/]+)$")
GUESS_PATH = re.compile(r"^/games/([^/]+)/guesses$")
# /duels/{id}, or /duels/{id}/join, /duels/{id}/secret, /duels/{id}/guesses
DUEL_PATH = re.compile(r"^/duels/([^/]+)(?:/(join|secret|guesses))?$")


class Handler(BaseHTTPRequestHandler):
    store = None  # practice-mode GameStore, set by make_server
    players = None  # PlayerStore, set by make_server
    duels = None  # DuelStore, set by make_server

    def log_message(self, format, *args):
        pass  # keep test output quiet

    def _send(self, status, body):
        data = json.dumps(body).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def _error(self, status, message):
        self._send(status, {"error": message})

    def _read_json(self, required=False):
        length = int(self.headers.get("Content-Length") or 0)
        raw = self.rfile.read(length) if length else b""
        if not raw.strip():
            if required:
                raise BadRequest("request body must be JSON")
            return {}
        try:
            body = json.loads(raw)
        except ValueError:
            raise BadRequest("request body is not valid JSON")
        if not isinstance(body, dict):
            raise BadRequest("request body must be a JSON object")
        return body

    def _authenticate(self):
        header = self.headers.get("Authorization") or ""
        token = header[len("Bearer "):] if header.startswith("Bearer ") else None
        return self.players.authenticate(token)

    def _dispatch(self, method):
        path = self.path.split("?", 1)[0].rstrip("/") or "/"
        try:
            # Milestone 1: practice mode
            if method == "GET" and path == "/health":
                return self._send(200, {"status": "ok"})
            if method == "POST" and path == "/games":
                self._read_json()  # body may be empty or {}; anything else is ignored
                game = self.store.create()
                return self._send(201, game.to_dict())
            m = GUESS_PATH.match(path)
            if method == "POST" and m:
                body = self._read_json(required=True)
                if "guess" not in body:
                    raise BadRequest('body must contain "guess"')
                game, feedback = self.store.guess(m.group(1), body["guess"])
                resp = {
                    "feedback": feedback,
                    "status": game.status,
                    "guessesLeft": game.guesses_left,
                }
                if game.is_finished():
                    resp["secret"] = list(game.secret)
                return self._send(200, resp)
            m = GAME_PATH.match(path)
            if method == "GET" and m:
                return self._send(200, self.store.get(m.group(1)).to_dict())

            # Milestone 2: players and duels
            if path == "/players":
                if method != "POST":
                    return self._error(405, "method not allowed")
                body = self._read_json(required=True)
                if "name" not in body:
                    raise BadRequest('body must contain "name"')
                player = self.players.create(body["name"])
                return self._send(201, {"playerId": player.id, "token": player.token, "name": player.name})
            if path == "/lobby":
                if method != "GET":
                    return self._error(405, "method not allowed")
                self._authenticate()
                return self._send(200, self.duels.lobby())
            if path == "/duels":
                if method != "POST":
                    return self._error(405, "method not allowed")
                player = self._authenticate()
                self._read_json()  # body is ignored
                return self._send(201, self.duels.create(player))
            m = DUEL_PATH.match(path)
            if m:
                duel_id, action = m.group(1), m.group(2)
                if action is None:
                    if method != "GET":
                        return self._error(405, "method not allowed")
                    player = self._authenticate()
                    return self._send(200, self.duels.get(duel_id, player))
                if method != "POST":
                    return self._error(405, "method not allowed")
                player = self._authenticate()
                if action == "join":
                    return self._send(200, self.duels.join(duel_id, player))
                if action == "secret":
                    body = self._read_json(required=True)
                    if "secret" not in body:
                        raise BadRequest('body must contain "secret"')
                    return self._send(200, self.duels.set_secret(duel_id, player, body["secret"]))
                # action == "guesses"
                body = self._read_json(required=True)
                if "guess" not in body:
                    raise BadRequest('body must contain "guess"')
                return self._send(200, self.duels.guess(duel_id, player, body["guess"]))

            if path in ("/health", "/games", "/players", "/lobby", "/duels") or GAME_PATH.match(path) or GUESS_PATH.match(path):
                return self._error(405, "method not allowed")
            return self._error(404, "not found")
        except ApiError as exc:
            return self._error(exc.status, str(exc))

    def do_GET(self):
        self._dispatch("GET")

    def do_POST(self):
        self._dispatch("POST")


def make_server(host, port, store=None, players=None, duels=None):
    handler = type(
        "BoundHandler",
        (Handler,),
        {
            "store": store or GameStore(),
            "players": players or PlayerStore(),
            "duels": duels or DuelStore(),
        },
    )
    server = ThreadingHTTPServer((host, port), handler)
    server.daemon_threads = True
    return server
