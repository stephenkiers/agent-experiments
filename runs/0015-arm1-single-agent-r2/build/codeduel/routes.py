"""The endpoints: what each URL does, and which status code each error gets.

Every action takes a Request, then the parts captured from the path, and
returns (status, JSON payload).
"""

import json
import re
from dataclasses import dataclass
from functools import wraps
from http import HTTPStatus

from . import rules
from .accounts import (InvalidAccount, NotAnAccount, UsernameTaken, WrongLogin,
                       WrongPassword)
from .duel import DuelConflict, DuelNotFound, NotYourDuel, PrivateDuel
from .game import (GameFinished, GameNotFound, HintRefused, NotYourGame,
                   SignInNeeded)
from .players import InvalidName, PlayerDeleted, PlayerNotFound


class Unauthorized(Exception):
    pass


class InvalidPrivate(Exception):
    pass


@dataclass
class Request:
    app: object  # has .games, .players, .accounts and .duels
    headers: object
    body: bytes

    def token(self):
        """The bearer token sent with the request, or None."""
        scheme, _, token = self.headers.get("Authorization", "").partition(" ")
        return token.strip() if scheme.lower() == "bearer" else None

    def player(self):
        """The player whose valid token was sent, or None."""
        token = self.token()
        return None if token is None else self.app.players.find(token)

    def field(self, name, default=None):
        """A field of the JSON body, or `default` if missing or unreadable.

        A missing value is passed on to the game, so that problems such as an unknown or
        finished game are still reported as such.
        """
        try:
            data = json.loads(self.body)
        except (ValueError, RecursionError):
            return default
        return data.get(name, default) if isinstance(data, dict) else default


def signed_in(action):
    """Pass the calling player to the action, or refuse with 401."""

    @wraps(action)
    def wrapper(request, *args):
        player = request.player()
        if player is None:
            raise Unauthorized
        return action(request, player, *args)

    return wrapper


def _difficulty(request):
    return rules.parse_difficulty(
        request.field("difficulty", rules.NORMAL.name))


def _private(request):
    private = request.field("private", False)
    if not isinstance(private, bool):
        raise InvalidPrivate
    return private


def health(request):
    return HTTPStatus.OK, {"status": "ok"}


def create_game(request):
    player = request.player()
    # A bad token is refused, so no child gets an anonymous game by mistake.
    if player is None and "Authorization" in request.headers:
        raise Unauthorized
    return HTTPStatus.CREATED, request.app.games.create(
        _difficulty(request), player)


def get_game(request, game_id):
    return HTTPStatus.OK, request.app.games.state(game_id, request.player())


def make_guess(request, game_id):
    return HTTPStatus.OK, request.app.games.guess(
        game_id, request.field("guess"), request.player())


def take_hint(request, game_id):
    return HTTPStatus.OK, request.app.games.hint(game_id, request.player())


def _identity(player, token):
    return {"playerId": player.id, "token": token, "name": player.name}


def create_player(request):
    player, token = request.app.players.create(request.field("name"))
    return HTTPStatus.CREATED, _identity(player, token)


def create_account(request):
    player, token = request.app.accounts.create(
        request.field("username"), request.field("password"))
    return HTTPStatus.CREATED, _identity(player, token)


def log_in(request):
    player, token = request.app.accounts.log_in(
        request.field("username"), request.field("password"))
    return HTTPStatus.OK, _identity(player, token)


@signed_in
def log_out(request, player):
    request.app.players.revoke_token(request.token())
    return HTTPStatus.OK, {"ok": True}


@signed_in
def get_me(request, player):
    return HTTPStatus.OK, {
        "playerId": player.id, "name": player.name, "account": player.account}


@signed_in
def delete_me(request, player):
    request.app.accounts.delete(
        player, request.field("password"), request.app.duels)
    return HTTPStatus.OK, {"ok": True}


@signed_in
def get_my_duels(request, player):
    return HTTPStatus.OK, {"duels": request.app.duels.of_player(player)}


@signed_in
def get_my_games(request, player):
    return HTTPStatus.OK, {"games": request.app.games.of_player(player)}


@signed_in
def get_player_stats(request, player, player_id):
    subject = request.app.players.get(player_id)  # anyone may look at anyone
    if subject.deleted:
        raise PlayerNotFound
    return HTTPStatus.OK, {
        "playerId": subject.id, "name": subject.name,
        **request.app.duels.stats(subject)}


def get_leaderboard(request):
    return HTTPStatus.OK, {"leaders": request.app.duels.leaderboard()}


@signed_in
def create_duel(request, player):
    return HTTPStatus.CREATED, request.app.duels.create(
        player, _difficulty(request), _private(request))


@signed_in
def get_lobby(request, player):
    return HTTPStatus.OK, {"duels": request.app.duels.lobby()}


@signed_in
def get_duel(request, player, duel_id):
    return HTTPStatus.OK, request.app.duels.state(duel_id, player)


@signed_in
def join_duel(request, player, duel_id):
    return HTTPStatus.OK, request.app.duels.join(duel_id, player)


@signed_in
def join_duel_by_code(request, player):
    return HTTPStatus.OK, request.app.duels.join_by_code(
        request.field("code"), player)


@signed_in
def set_secret(request, player, duel_id):
    return HTTPStatus.OK, request.app.duels.set_secret(
        duel_id, player, request.field("secret"))


@signed_in
def make_duel_guess(request, player, duel_id):
    return HTTPStatus.OK, request.app.duels.guess(
        duel_id, player, request.field("guess"))


@signed_in
def forfeit_duel(request, player, duel_id):
    return HTTPStatus.OK, request.app.duels.forfeit(duel_id, player)


@signed_in
def rematch_duel(request, player, duel_id):
    created, state = request.app.duels.rematch(duel_id, player)
    return HTTPStatus.CREATED if created else HTTPStatus.OK, state


ROUTES = tuple((method, re.compile(path), action) for method, path, action in (
    ("GET", r"/health", health),
    ("POST", r"/games", create_game),
    ("GET", r"/games/([^/]+)", get_game),
    ("POST", r"/games/([^/]+)/guesses", make_guess),
    ("POST", r"/games/([^/]+)/hint", take_hint),
    ("POST", r"/players", create_player),
    ("GET", r"/players/([^/]+)/stats", get_player_stats),
    ("POST", r"/accounts", create_account),
    ("POST", r"/login", log_in),
    ("POST", r"/logout", log_out),
    ("GET", r"/me", get_me),
    ("POST", r"/me/delete", delete_me),
    ("GET", r"/me/duels", get_my_duels),
    ("GET", r"/me/games", get_my_games),
    ("POST", r"/duels", create_duel),
    ("POST", r"/duels/join-by-code", join_duel_by_code),
    ("GET", r"/lobby", get_lobby),
    ("GET", r"/leaderboard", get_leaderboard),
    ("GET", r"/duels/([^/]+)", get_duel),
    ("POST", r"/duels/([^/]+)/join", join_duel),
    ("POST", r"/duels/([^/]+)/secret", set_secret),
    ("POST", r"/duels/([^/]+)/guesses", make_duel_guess),
    ("POST", r"/duels/([^/]+)/forfeit", forfeit_duel),
    ("POST", r"/duels/([^/]+)/rematch", rematch_duel),
))

# Exception -> (status, message). A None message means: use the exception's own.
ERRORS = {
    rules.InvalidCode: (HTTPStatus.BAD_REQUEST, None),
    rules.InvalidDifficulty: (HTTPStatus.BAD_REQUEST, None),
    InvalidName: (HTTPStatus.BAD_REQUEST, None),
    InvalidAccount: (HTTPStatus.BAD_REQUEST, None),
    InvalidPrivate: (HTTPStatus.BAD_REQUEST, "Private must be true or false."),
    UsernameTaken: (HTTPStatus.CONFLICT, "That username is taken. Try another."),
    WrongLogin: (HTTPStatus.UNAUTHORIZED, "Wrong username or password."),
    Unauthorized: (HTTPStatus.UNAUTHORIZED, "Pick a name first."),
    SignInNeeded: (HTTPStatus.UNAUTHORIZED, "Pick a name first."),
    PlayerDeleted: (HTTPStatus.UNAUTHORIZED, "Pick a name first."),
    NotAnAccount: (HTTPStatus.CONFLICT, "Guests have no account to delete."),
    WrongPassword: (HTTPStatus.FORBIDDEN, "Wrong password."),
    NotYourGame: (HTTPStatus.FORBIDDEN, "This game belongs to someone else."),
    NotYourDuel: (HTTPStatus.FORBIDDEN, "You're not playing in this duel."),
    PrivateDuel: (HTTPStatus.FORBIDDEN,
                  "This duel is private. You need its code to join."),
    GameNotFound: (HTTPStatus.NOT_FOUND, "We can't find that game."),
    DuelNotFound: (HTTPStatus.NOT_FOUND, "We can't find that duel."),
    PlayerNotFound: (HTTPStatus.NOT_FOUND, "We can't find that player."),
    GameFinished: (HTTPStatus.CONFLICT, "This game is over. Start a new one!"),
    HintRefused: (HTTPStatus.CONFLICT, None),
    DuelConflict: (HTTPStatus.CONFLICT, None),
}
