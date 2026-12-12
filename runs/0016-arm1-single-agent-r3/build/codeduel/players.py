"""Players: guests and accounts, and the tokens that show who is calling."""

import hashlib
import hmac
import re
import secrets
import threading
import unicodedata
import uuid
from dataclasses import asdict, dataclass

MAX_NAME_LENGTH = 20
MIN_PASSWORD_LENGTH = 4
USERNAME = re.compile(r"[A-Za-z0-9_]{3,20}")
HASH_ITERATIONS = 600_000
DELETED_NAME = "deleted player"


class InvalidName(ValueError):
    pass


class InvalidAccount(ValueError):
    pass


class UsernameTaken(Exception):
    pass


class UnknownPlayer(Exception):
    pass


class WrongPassword(Exception):
    pass


class NoAccount(Exception):
    pass


class Unauthorised(Exception):
    pass


class WrongLogin(Unauthorised):
    pass


@dataclass(frozen=True)
class Player:
    id: str
    name: str
    account: bool = False
    deleted: bool = False


def parse_name(value):
    """Return the name without outer spaces, or raise InvalidName."""
    name = value.strip() if isinstance(value, str) else ""
    # Unicode categories: C* is control and unassigned, Z* is spaces.
    categories = [unicodedata.category(c) for c in name]
    if (
        not 1 <= len(name) <= MAX_NAME_LENGTH
        # No line breaks or broken characters. (Cf is allowed: emoji use it.)
        or any(c in ("Cc", "Cs", "Zl", "Zp") for c in categories)
        # At least one character that can be seen.
        or all(c[0] in "CZ" for c in categories)
    ):
        raise InvalidName(f"Pick a name of 1 to {MAX_NAME_LENGTH} characters.")
    return name


def _is_username(value):
    return isinstance(value, str) and USERNAME.fullmatch(value) is not None


def _hash_password(password, salt, iterations):
    # surrogatepass: JSON can carry half characters, which are still a password.
    data = password.encode("utf-8", "surrogatepass")
    return hashlib.pbkdf2_hmac("sha256", data, salt, iterations).hex()


def _password_matches(password, login):
    if not isinstance(password, str):
        return False
    salt = bytes.fromhex(login["salt"])
    attempt = _hash_password(password, salt, login["iterations"])
    return hmac.compare_digest(attempt, login["hash"])


def _hash_token(token):
    """Only hashes are saved, so the saved data can't be used to log in."""
    return hashlib.sha256(token.encode("utf-8", "surrogatepass")).hexdigest()


class Players:
    def __init__(self, store):
        self._store = store
        self._players = {i: Player(**data) for i, data in store.load("player").items()}
        self._tokens = store.load("token")  # token hash -> player id
        self._accounts = store.load("account")  # lower-case username -> login details
        self._lock = threading.Lock()

    def create_guest(self, name):
        player = Player(uuid.uuid4().hex, parse_name(name))
        with self._lock:
            return self._log_in(player, ("player", player.id, asdict(player)))

    def create_account(self, username, password):
        if not _is_username(username):
            raise InvalidAccount("Pick a username of 3 to 20 letters, numbers or _.")
        if not isinstance(password, str) or len(password) < MIN_PASSWORD_LENGTH:
            raise InvalidAccount(
                f"Pick a password of at least {MIN_PASSWORD_LENGTH} characters."
            )
        # Hashing is slow on purpose, so it is done outside the lock.
        salt = secrets.token_bytes(16)
        login = {
            "salt": salt.hex(),
            "iterations": HASH_ITERATIONS,
            "hash": _hash_password(password, salt, HASH_ITERATIONS),
        }
        player = Player(uuid.uuid4().hex, username, account=True)
        login["playerId"] = player.id
        key = username.lower()
        with self._lock:
            if key in self._accounts:
                raise UsernameTaken("Someone already has that username.")
            result = self._log_in(
                player,
                ("player", player.id, asdict(player)),
                ("account", key, login),
            )
            self._accounts[key] = login
            return result

    def log_in(self, username, password):
        wrong = WrongLogin("That username or password is not right.")
        if not _is_username(username) or not isinstance(password, str):
            raise wrong
        key = username.lower()
        with self._lock:
            login = self._accounts.get(key)
        if login is None:
            raise wrong
        if not _password_matches(password, login):
            raise wrong
        with self._lock:
            # The account may have been deleted while we were hashing.
            if self._accounts.get(key) is not login:
                raise wrong
            return self._log_in(self._players[login["playerId"]])

    def check_password(self, player, password):
        """Raise unless the player has an account with this password."""
        if not player.account:
            raise NoAccount("Guests don't have an account to delete.")
        with self._lock:
            login = self._accounts.get(player.name.lower())
        # No login, or someone else's: the account was deleted a moment ago.
        if login is None or login["playerId"] != player.id:
            raise Unauthorised("Pick a name before you play.")
        if not _password_matches(password, login):
            raise WrongPassword("That password is not right.")

    def delete(self, player_id, records=(), deletions=()):
        """Delete the account: its login, its tokens and its name.

        The player id stays, so that old duels still make sense. The other
        records and deletions are saved together with this.
        """
        with self._lock:
            player = self._players[player_id]
            if player.deleted:
                raise Unauthorised("Pick a name before you play.")
            key = player.name.lower()
            tokens = [t for t, owner in self._tokens.items() if owner == player_id]
            gone = Player(player_id, DELETED_NAME, deleted=True)
            self._store.save(
                *records,
                ("player", player_id, asdict(gone)),
                delete=[*deletions, ("account", key), *(("token", t) for t in tokens)],
            )
            self._players[player_id] = gone
            del self._accounts[key]
            for token in tokens:
                del self._tokens[token]

    def get(self, player_id):
        with self._lock:
            try:
                return self._players[player_id]
            except KeyError:
                raise UnknownPlayer("We can't find that player.") from None

    def find(self, token):
        with self._lock:
            return self._players[self._tokens[self._known_key(token)]]

    def log_out(self, token):
        """End this one token. The player's other tokens keep working."""
        with self._lock:
            key = self._known_key(token)
            self._store.delete("token", key)
            del self._tokens[key]

    def _known_key(self, token):
        """Return the token's hash, or raise Unauthorised. The caller holds the lock."""
        key = _hash_token(token)
        if key not in self._tokens:
            raise Unauthorised("Pick a name before you play.")
        return key

    def _log_in(self, player, *records):
        """Give the player a new token, saved along with any other records.

        The caller holds the lock.
        """
        token = secrets.token_urlsafe(32)
        key = _hash_token(token)
        self._store.save(*records, ("token", key, player.id))
        self._players[player.id] = player
        self._tokens[key] = player.id
        return {"playerId": player.id, "token": token, "name": player.name}
