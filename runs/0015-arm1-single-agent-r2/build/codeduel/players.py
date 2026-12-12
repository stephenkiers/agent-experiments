"""Players, guests and account holders alike, and the tokens that identify them."""

import hashlib
import secrets
import threading
import unicodedata
import uuid
from dataclasses import dataclass

MAX_NAME_LENGTH = 20


class InvalidName(ValueError):
    pass


class PlayerNotFound(Exception):
    pass


class PlayerDeleted(Exception):
    """The account was deleted while this request was being handled."""


DELETED_NAME = "deleted player"


@dataclass(eq=False)
class Player:
    """There is one object per player, so everything sees a deletion at once."""

    id: str
    name: str
    account: bool = False
    deleted: bool = False

    def __deepcopy__(self, memo):
        return self  # copying a duel must not copy the people in it


def parse_name(value):
    """Return the tidied name, or raise InvalidName. Names need not be unique."""
    name = value.strip() if isinstance(value, str) else ""
    categories = [unicodedata.category(c) for c in name]
    # Cc: control characters. Cs: half a character. Zl and Zp: line breaks.
    broken = any(c in ("Cc", "Cs", "Zl", "Zp") for c in categories)
    # A name made only of invisible characters is as good as empty.
    visible = any(c[0] not in "CZ" for c in categories)
    if broken or not visible or len(name) > MAX_NAME_LENGTH:
        raise InvalidName(f"Pick a name of 1 to {MAX_NAME_LENGTH} characters.")
    return name


def _token_key(token):
    """Tokens are saved hashed, so the saved data cannot be used to sign in."""
    return hashlib.sha256(token.encode("utf-8", "surrogatepass")).hexdigest()


class PlayerStore:
    def __init__(self, database):
        self._database = database
        self._lock = threading.Lock()
        self._players = {
            player_id: Player(player_id, record["name"], record["account"],
                              record.get("deleted", False))
            for player_id, record in database.load("player")}
        self._by_token = {
            key: self._players[record["playerId"]]
            for key, record in database.load("token")}

    def create(self, name):
        """Create a guest. Return (player, token)."""
        return self._add(Player(uuid.uuid4().hex, parse_name(name)))

    def create_account_player(self, name, account_record):
        """Like create, for an account holder.

        `account_record` takes the player and returns a record to save along
        with it, so that neither can exist without the other.
        """
        player = Player(uuid.uuid4().hex, name, account=True)
        return self._add(player, account_record(player))

    def new_token(self, player):
        token = secrets.token_urlsafe(32)
        key = _token_key(token)
        with self._lock:
            if player.deleted:
                raise PlayerDeleted
            self._database.save(("token", key, {"playerId": player.id}))
            self._by_token[key] = player
        return token

    def revoke_token(self, token):
        """End this one token. The player's other tokens keep working."""
        key = _token_key(token)
        with self._lock:
            self._database.delete("token", key)
            self._by_token.pop(key, None)

    def delete(self, player, save=(), delete=()):
        """Erase the player's name and end all their tokens.

        The id stays, for the duels that mention it. The other records to
        `save` and `delete` are changed along with it: all of it, or none.
        """
        with self._lock:
            keys = [key for key, owner in self._by_token.items()
                    if owner is player]
            record = {"name": DELETED_NAME, "account": False, "deleted": True}
            self._database.change(
                save=[("player", player.id, record), *save],
                delete=[*(("token", key) for key in keys), *delete])
            for key in keys:
                del self._by_token[key]
            player.name, player.account, player.deleted = DELETED_NAME, False, True

    def get(self, player_id):
        with self._lock:
            try:
                return self._players[player_id]
            except KeyError:
                raise PlayerNotFound from None

    def find(self, token):
        """Return the player holding this token, or None."""
        with self._lock:
            return self._by_token.get(_token_key(token))

    def _add(self, player, *extra_records):
        token = secrets.token_urlsafe(32)
        key = _token_key(token)
        with self._lock:
            self._database.save(
                ("player", player.id,
                 {"name": player.name, "account": player.account}),
                ("token", key, {"playerId": player.id}),
                *extra_records)
            self._players[player.id] = player
            self._by_token[key] = player
        return player, token
