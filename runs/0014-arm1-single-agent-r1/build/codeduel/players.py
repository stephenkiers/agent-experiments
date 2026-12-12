"""Player identities: guests, accounts and the tokens that prove who is calling.

A token lasts until it is logged out. Each login adds one, and logging out ends
only that one.
"""

import hashlib
import re
import secrets
import threading
import uuid
from dataclasses import dataclass

from . import passwords
from .changes import Change

MAX_NAME_LENGTH = 20
USERNAME = re.compile(r"[A-Za-z0-9_]{3,20}")


class UnknownPlayer(LookupError):
    pass


class InvalidName(ValueError):
    """The name cannot be used. The message is shown to the player."""


class UsernameTaken(Exception):
    pass


class WrongLogin(Exception):
    pass


@dataclass(frozen=True)
class Player:
    id: str  # public: other players see it
    name: str
    account: bool = False


def parse_name(value):
    """Return the name without surrounding spaces. Two players may share a name."""
    name = value.strip() if isinstance(value, str) else ""
    if not 1 <= len(name) <= MAX_NAME_LENGTH:
        raise InvalidName(f"Pick a name with 1 to {MAX_NAME_LENGTH} characters.")
    return name


def _is_username(value):
    return isinstance(value, str) and USERNAME.fullmatch(value) is not None


def _token_key(token):
    """Only this hash is kept, so the saved data holds no usable tokens."""
    return hashlib.sha256(token.encode("utf-8", "surrogatepass")).hexdigest()


class PlayerStore:
    """Thread-safe. A token is as good as a password, so only its owner gets it."""

    def __init__(self, database):
        self._database = database
        self._lock = threading.Lock()
        self._players = {
            key: Player(key, data["name"], data["account"])
            for key, data in database.read("player").items()
        }
        self._tokens = database.read("token")  # token hash -> player id
        self._accounts = database.read("account")  # lower-case username -> record

    def create_guest(self, name):
        player = Player(uuid.uuid4().hex, parse_name(name))
        with self._lock:
            return player, self._add_token(player)

    def sign_up(self, username, password):
        """Make an account. Capitals do not tell usernames apart."""
        if not _is_username(username):
            raise InvalidName("A username is 3 to 20 letters, numbers or _.")
        stored = passwords.protect(password)  # slow, so done outside the lock
        key = username.lower()
        player = Player(uuid.uuid4().hex, username, account=True)
        with self._lock:
            if key in self._accounts:
                raise UsernameTaken
            account = {"playerId": player.id, **stored}
            token = self._add_token(player, ("account", key, account))
            self._accounts[key] = account
            return player, token

    def log_in(self, username, password):
        with self._lock:
            key = username.lower() if _is_username(username) else None
            account = self._accounts.get(key)
        if account is None or not passwords.matches(password, account):
            raise WrongLogin
        with self._lock:
            # The account may have been deleted while the password was checked.
            if self._accounts.get(key) is not account:
                raise WrongLogin
            player = self._players[account["playerId"]]
            return player, self._add_token(player)

    def has_password(self, player, password):
        """Whether this is the password of the player's account."""
        with self._lock:
            account = self._accounts.get(player.name.lower())
        if account is None or account["playerId"] != player.id:
            return False
        return passwords.matches(password, account)

    def delete(self, player, *changes):
        """Remove an account and save the other stores' changes, all or nothing.

        The lock is held throughout, so no login can add a token meanwhile.
        """
        username = player.name.lower()
        with self._lock:
            tokens = [key for key, owner in self._tokens.items() if owner == player.id]
            deletes = [("player", player.id), ("account", username)]
            deletes += [("token", key) for key in tokens]
            self._database.write(
                *(record for change in changes for record in change.writes),
                delete=deletes + [key for change in changes for key in change.deletes],
            )
            del self._players[player.id]
            del self._accounts[username]
            for key in tokens:
                del self._tokens[key]
            for change in changes:
                change.apply()

    def get(self, player_id):
        """Return the player with this public id."""
        with self._lock:
            try:
                return self._players[player_id]
            except KeyError:
                raise UnknownPlayer from None

    def with_accounts(self):
        """Every player who has an account, so no guests."""
        with self._lock:
            return [player for player in self._players.values() if player.account]

    def find(self, token):
        """Return the player who owns the token, or None."""
        with self._lock:
            return self._players.get(self._tokens.get(_token_key(token)))

    def log_out(self, token):
        """End this one token. Return False if it was not a valid one."""
        key = _token_key(token)
        with self._lock:
            if key not in self._tokens:
                return False
            self._database.delete("token", key)
            del self._tokens[key]
            return True

    def _add_token(self, player, *records):
        """Save a new token, the player and any other records together."""
        token = secrets.token_urlsafe(32)
        key = _token_key(token)
        self._database.write(
            ("player", player.id, {"name": player.name, "account": player.account}),
            ("token", key, player.id),
            *records,
        )
        self._players[player.id] = player
        self._tokens[key] = player.id
        return token
