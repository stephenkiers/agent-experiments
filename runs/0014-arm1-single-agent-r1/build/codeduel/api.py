"""Maps requests to game actions. Knows about status codes, not about sockets."""

import json
import re
import threading

from . import games, leaderboard, rules
from .duels import (
    DuelStore,
    NotAllowed,
    NotYourDuel,
    PrivateDuel,
    UnknownDuel,
)
from .games import GameStore
from .passwords import InvalidPassword
from .players import (
    InvalidName,
    PlayerStore,
    UnknownPlayer,
    UsernameTaken,
    WrongLogin,
)
from .storage import Database


class ApiError(Exception):
    def __init__(self, status, message):
        super().__init__(message)
        self.status = status
        self.message = message


class App:
    """Everything the server remembers, loaded from and saved to data_dir."""

    def __init__(self, data_dir, make_secret=rules.new_secret):
        self.database = Database(data_dir)
        self.games = GameStore(self.database, make_secret)
        self.players = PlayerStore(self.database)
        self.duels = DuelStore(self.database)
        # Held while acting for a token's owner, so that an account is never
        # deleted halfway through something its player is doing.
        self.lock = threading.Lock()


def _parse_body(body):
    """Return the JSON object in the body; an empty body means {}."""
    if not body.strip():
        return {}
    try:
        data = json.loads(body)
    except (ValueError, RecursionError):
        data = None
    if not isinstance(data, dict):
        raise ApiError(400, "That message could not be read. Send a JSON object.")
    return data


def _requested_mode(data):
    return rules.parse_difficulty(data.get("difficulty", rules.NORMAL.name))


def _health(app, body):
    return 200, {"status": "ok"}


def _signed_in_as(player, token):
    return {"playerId": player.id, "token": token, "name": player.name}


def _create_player(app, body):
    name = _parse_body(body).get("name")
    return 201, _signed_in_as(*app.players.create_guest(name))


def _create_account(app, body):
    data = _parse_body(body)
    created = app.players.sign_up(data.get("username"), data.get("password"))
    return 201, _signed_in_as(*created)


def _log_in(app, body):
    data = _parse_body(body)
    found = app.players.log_in(data.get("username"), data.get("password"))
    return 200, _signed_in_as(*found)


def _bearer_token(authorization):
    """Return the token in the Authorization header, or "" if there is none."""
    scheme, _, token = (authorization or "").partition(" ")
    return token.strip() if scheme.lower() == "bearer" else ""


def _unknown_caller():
    return ApiError(401, "We don't know who you are. Pick a name first.")


def _log_out(app, body, authorization):
    # Needs the token itself, not the player, so it is not wrapped like others.
    if not app.players.log_out(_bearer_token(authorization)):
        raise _unknown_caller()
    return 200, {"ok": True}


def _delete_account(app, body, authorization):
    # Not wrapped like others: the slow password check is done without the lock.
    token = _bearer_token(authorization)
    player = app.players.find(token)
    if player is None:
        raise _unknown_caller()
    if not player.account:
        raise ApiError(409, "Guests have no account to delete.")
    if not app.players.has_password(player, _parse_body(body).get("password")):
        raise ApiError(403, "That password is not right.")
    with app.lock:
        # The token may have stopped working while the password was checked.
        if app.players.find(token) is None:
            raise _unknown_caller()
        app.players.delete(
            player, app.duels.removal_of(player), app.games.removal_of(player)
        )
    return 200, {"ok": True}


def _leaderboard(app, body):
    players = app.players.with_accounts()
    return 200, {"leaders": leaderboard.leaders(players, app.duels.tallies())}


# Practice games can be anonymous, so their actions may be given no player.


def _create_game(app, body, player):
    return 201, app.games.create(_requested_mode(_parse_body(body)), player)


def _get_game(app, body, player, game_id):
    return 200, app.games.state(game_id, player)


def _add_guess(app, body, player, game_id):
    # An unknown or finished game is reported even if the body is also bad.
    if app.games.state(game_id, player)["status"] != games.IN_PROGRESS:
        raise games.GameFinished
    guess = _parse_body(body).get("guess")
    return 200, app.games.guess(game_id, guess, player)


def _add_hint(app, body, player, game_id):
    return 200, app.games.hint(game_id, player)


# Actions from here to the routes are always given the player who is calling.


def _my_games(app, body, player):
    return 200, {"games": app.games.of_player(player)}


def _me(app, body, player):
    return 200, {"playerId": player.id, "name": player.name, "account": player.account}


def _my_duels(app, body, player):
    return 200, {"duels": app.duels.of_player(player)}


def _player_stats(app, body, player, player_id):
    # Any player may see any player's statistics.
    subject = app.players.get(player_id)
    return 200, {
        "playerId": subject.id,
        "name": subject.name,
        **app.duels.stats(subject),
    }


def _create_duel(app, body, player):
    data = _parse_body(body)
    private = data.get("private", False)
    if not isinstance(private, bool):
        raise ApiError(400, '"private" must be true or false.')
    return 201, app.duels.create(player, _requested_mode(data), private)


def _lobby(app, body, player):
    return 200, {"duels": app.duels.lobby()}


def _get_duel(app, body, player, duel_id):
    return 200, app.duels.state(duel_id, player)


def _join_duel(app, body, player, duel_id):
    _parse_body(body)
    return 200, app.duels.join(duel_id, player)


def _join_by_code(app, body, player):
    return 200, app.duels.join_by_code(_parse_body(body).get("code"), player)


def _set_secret(app, body, player, duel_id):
    # As in practice mode, "not now" is reported even if the body is also bad.
    app.duels.check_may_set_secret(duel_id, player)
    return 200, app.duels.set_secret(duel_id, player, _parse_body(body).get("secret"))


def _duel_guess(app, body, player, duel_id):
    app.duels.check_may_guess(duel_id, player)
    return 200, app.duels.guess(duel_id, player, _parse_body(body).get("guess"))


def _forfeit(app, body, player, duel_id):
    return 200, app.duels.forfeit(duel_id, player)


def _rematch(app, body, player, duel_id):
    created, state = app.duels.rematch(duel_id, player)
    return 201 if created else 200, state


def _signed_in(action):
    """Wrap an action so that it needs a token and receives its player."""

    def checked(app, body, authorization, *args):
        with app.lock:
            player = app.players.find(_bearer_token(authorization))
            if player is None:
                raise _unknown_caller()
            return action(app, body, player, *args)

    return checked


def _token_optional(action):
    """Wrap an action that receives the caller's player, or None without one."""

    def checked(app, body, authorization, *args):
        with app.lock:
            player = app.players.find(_bearer_token(authorization))
            return action(app, body, player, *args)

    return checked


def _anonymous_or_signed_in(action):
    """Like _token_optional, but a header that is sent must hold a valid token."""
    signed_in = _signed_in(action)

    def checked(app, body, authorization, *args):
        if authorization is None:
            return action(app, body, None, *args)
        return signed_in(app, body, authorization, *args)

    return checked


def _public(action):
    """Wrap an action that anyone may call."""

    def unchecked(app, body, authorization, *args):
        return action(app, body, *args)

    return unchecked


ROUTES = (
    ("GET", re.compile(r"/health"), _public(_health)),
    ("POST", re.compile(r"/games"), _anonymous_or_signed_in(_create_game)),
    ("GET", re.compile(r"/games/([^/]+)"), _token_optional(_get_game)),
    ("POST", re.compile(r"/games/([^/]+)/guesses"), _token_optional(_add_guess)),
    ("POST", re.compile(r"/games/([^/]+)/hint"), _token_optional(_add_hint)),
    ("POST", re.compile(r"/players"), _public(_create_player)),
    ("POST", re.compile(r"/accounts"), _public(_create_account)),
    ("POST", re.compile(r"/login"), _public(_log_in)),
    ("POST", re.compile(r"/logout"), _log_out),
    ("POST", re.compile(r"/me/delete"), _delete_account),
    ("GET", re.compile(r"/leaderboard"), _public(_leaderboard)),
    ("GET", re.compile(r"/players/([^/]+)/stats"), _signed_in(_player_stats)),
    ("GET", re.compile(r"/me"), _signed_in(_me)),
    ("GET", re.compile(r"/me/games"), _signed_in(_my_games)),
    ("GET", re.compile(r"/me/duels"), _signed_in(_my_duels)),
    ("POST", re.compile(r"/duels"), _signed_in(_create_duel)),
    ("GET", re.compile(r"/lobby"), _signed_in(_lobby)),
    ("GET", re.compile(r"/duels/([^/]+)"), _signed_in(_get_duel)),
    ("POST", re.compile(r"/duels/join-by-code"), _signed_in(_join_by_code)),
    ("POST", re.compile(r"/duels/([^/]+)/join"), _signed_in(_join_duel)),
    ("POST", re.compile(r"/duels/([^/]+)/secret"), _signed_in(_set_secret)),
    ("POST", re.compile(r"/duels/([^/]+)/guesses"), _signed_in(_duel_guess)),
    ("POST", re.compile(r"/duels/([^/]+)/forfeit"), _signed_in(_forfeit)),
    ("POST", re.compile(r"/duels/([^/]+)/rematch"), _signed_in(_rematch)),
)


def handle(app, method, path, body, authorization=None):
    """Return (status code, JSON-ready response body)."""
    try:
        for route_method, pattern, action in ROUTES:
            match = pattern.fullmatch(path)
            if match and method == route_method:
                return action(app, body, authorization, *match.groups())
        raise ApiError(404, "There is nothing here.")
    except ApiError as error:
        return error.status, {"error": error.message}
    except (
        rules.InvalidDifficulty,
        rules.InvalidGuess,
        InvalidName,
        InvalidPassword,
    ) as error:
        return 400, {"error": str(error)}
    except UsernameTaken:
        return 409, {"error": "That username is taken. Try another one."}
    except WrongLogin:
        return 401, {"error": "That username and password don't match."}
    except games.UnknownGame:
        return 404, {"error": "We can't find that game."}
    except games.SignInNeeded:
        error = _unknown_caller()
        return error.status, {"error": error.message}
    except games.NotYourGame:
        return 403, {"error": "This game belongs to another player."}
    except games.GameFinished:
        return 409, {"error": "This game is over. Start a new one!"}
    except games.NoHint as error:
        return 409, {"error": str(error)}
    except UnknownPlayer:
        return 404, {"error": "We can't find that player."}
    except UnknownDuel:
        return 404, {"error": "We can't find that duel."}
    except NotYourDuel:
        return 403, {"error": "You are not playing in this duel."}
    except PrivateDuel:
        return 403, {"error": "This duel is private. Ask your friend for the code."}
    except NotAllowed as error:
        return 409, {"error": str(error)}
