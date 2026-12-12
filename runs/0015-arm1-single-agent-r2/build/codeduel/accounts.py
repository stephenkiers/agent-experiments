"""Accounts: a username and password that lead back to the same player."""

import hashlib
import hmac
import re
import secrets
import threading

from .players import PlayerDeleted

USERNAME = re.compile(r"[A-Za-z0-9_]{3,20}")
MIN_PASSWORD_LENGTH = 4
HASH_ITERATIONS = 600_000


class InvalidAccount(ValueError):
    """The message is shown to the player."""


class UsernameTaken(Exception):
    pass


class WrongLogin(Exception):
    pass


def _hash(password, salt, iterations):
    # surrogatepass: JSON can carry half a character, which is still a password.
    return hashlib.pbkdf2_hmac(
        "sha256", password.encode("utf-8", "surrogatepass"), salt, iterations)


class NotAnAccount(Exception):
    """Guests have no account to delete."""


class WrongPassword(Exception):
    pass


def _matches(account, password):
    attempt = _hash(
        password, bytes.fromhex(account["salt"]), account["iterations"])
    return hmac.compare_digest(attempt, bytes.fromhex(account["hash"]))


class AccountStore:
    """Usernames ignore letter case. Only salted password hashes are kept."""

    def __init__(self, database, players):
        self._database = database
        self._players = players
        self._lock = threading.Lock()
        self._accounts = dict(database.load("account"))  # by lower-case username

    def create(self, username, password):
        """Return (player, token)."""
        if not (isinstance(username, str) and USERNAME.fullmatch(username)):
            raise InvalidAccount(
                "Pick a username of 3 to 20 letters, numbers or _.")
        if not (isinstance(password, str) and len(password) >= MIN_PASSWORD_LENGTH):
            raise InvalidAccount(
                f"Pick a password of at least {MIN_PASSWORD_LENGTH} characters.")
        key = username.lower()
        salt = secrets.token_bytes(16)
        # Hashing is slow on purpose, so it happens outside the lock.
        account = {"salt": salt.hex(), "iterations": HASH_ITERATIONS,
                   "hash": _hash(password, salt, HASH_ITERATIONS).hex()}
        with self._lock:
            if key in self._accounts:
                raise UsernameTaken

            def record(player):
                account["playerId"] = player.id
                return ("account", key, account)

            player, token = self._players.create_account_player(username, record)
            self._accounts[key] = account
        return player, token

    def log_in(self, username, password):
        """Return (player, new token). Earlier tokens keep working."""
        if not (isinstance(username, str) and isinstance(password, str)
                and USERNAME.fullmatch(username)):
            raise WrongLogin
        with self._lock:
            account = self._accounts.get(username.lower())
        if account is None:
            raise WrongLogin
        if not _matches(account, password):
            raise WrongLogin
        player = self._players.get(account["playerId"])
        try:
            return player, self._players.new_token(player)
        except PlayerDeleted:
            raise WrongLogin from None

    def delete(self, player, password, duels):
        """Delete this player's account, given its password."""
        if player.deleted:
            raise PlayerDeleted
        if not player.account:
            raise NotAnAccount
        with self._lock:
            found = [(key, account) for key, account in self._accounts.items()
                     if account["playerId"] == player.id]
        if not found:
            raise PlayerDeleted
        key, account = found[0]
        if not (isinstance(password, str) and _matches(account, password)):
            raise WrongPassword
        with self._lock:
            # Another request may have deleted it while we were hashing.
            if self._accounts.get(key) is not account:
                raise PlayerDeleted
            duels.remove_player(player, lambda save, delete: self._players.delete(
                player, save, [("account", key), *delete]))
            del self._accounts[key]
