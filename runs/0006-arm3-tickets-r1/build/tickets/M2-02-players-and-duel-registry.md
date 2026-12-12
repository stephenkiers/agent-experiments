# M2-02: players and duel registry

Second of three tickets for milestone 2. Needs M2-01 (`codeduel/duel.py`) to be in the repository.

## Context

Code Duel is a Mastermind-style game for children (`BRIEF.md`). Milestone 2 adds duels between two players (`M2.md`, `CONTRACT-M2.md`). The design is in `PLAN-M2.md`. Python 3.9 or later, standard library only.

This ticket holds players and many duels in memory. No JSON or HTTP; M2-03 does that. `codeduel/registry.py` does the same job for practice games and is a good model. Do not change it.

`codeduel/duel.py` provides `Duel(host_id)` with `join(player_id)`, `set_secret(player_id, value)`, `guess(player_id, value) -> Feedback`, `check_player(player_id)`, `has_secret(id)`, `secret(id)`, `turns(id)`, `guesses_left(id)`, and properties `player_ids` (host first), `status`, `turn`, `winner`, `draw`, `max_guesses`. It raises `NotInDuel`, `NotAllowed` and `game.InvalidGuess`, and already enforces all the duel rules and their error order.

## Build

### `codeduel/players.py`

```python
class InvalidName(ValueError): ...   # str(e) is shown to the player

@dataclass(frozen=True)
class Player:
    id: str          # uuid.uuid4().hex
    name: str

class PlayerRegistry:
    def create(self, name) -> tuple            # (Player, token); InvalidName
    def authenticate(self, token) -> Player | None
```

- The token is `secrets.token_urlsafe(32)`, separate from the id. `Player` must not hold it.
- `authenticate` returns `None` for an unknown, empty or `None` token.
- `name` is whatever was decoded from JSON. It must be a string. Remove whitespace at both ends with `str.strip()`; the result must be 1 to 20 characters (`len`). Store and return the stripped name.
- Refuse a name holding any character whose `unicodedata.category` is `Cc`, `Cs`, `Cf`, `Zl` or `Zp`. Exception: allow U+200D and U+E0020 to U+E007F, which emoji are built from.
- The name must also hold at least one character whose category starts with `L`, `N`, `P` or `S`, so that it is visible.
- Duplicate names are allowed. There is no rude-word filter.
- Players are kept until the process ends. Guard the store with a lock.

### `codeduel/duel_registry.py`

```python
class UnknownDuel(Exception): ...   # str(e) is shown to the player

@dataclass(frozen=True)
class PlayerState:
    player: Player
    secret_set: bool
    turns: tuple            # of game.Turn
    guesses_left: int

@dataclass(frozen=True)
class DuelState:
    id: str
    status: str
    players: tuple          # of PlayerState, host first
    turn: str | None        # player id
    winner: str | None      # player id
    draw: bool
    max_guesses: int
    secrets: dict | None    # {player id: tuple}; None until finished

class DuelRegistry:
    def create(self, player) -> DuelState
    def lobby(self) -> list                           # of (duel_id, host Player)
    def join(self, duel_id, player) -> DuelState
    def get(self, duel_id, player) -> DuelState
    def set_secret(self, duel_id, player, value) -> DuelState
    def guess(self, duel_id, player, value) -> tuple  # (Feedback, DuelState)
```

- Ids are `uuid.uuid4().hex`. Add `from __future__ import annotations` for `X | None`.
- Each method taking `duel_id` raises `UnknownDuel` first, then lets the `Duel` errors through. `get` calls `check_player`, so outsiders cannot read a duel, even a waiting one. `join` is the one call open to non-players.
- The registry remembers each `Player` so that snapshots carry names.
- `lobby` lists only `WAITING` duels, oldest first, including the caller's own.
- **`secrets` is `None` unless the status is `finished`.** This is the only route by which a secret leaves the registry, so no other snapshot field may carry one.
- One `threading.Lock` covers every lookup, change and snapshot. Snapshots do not change after they are returned.
- A player may be in any number of duels. Nothing expires.

## Tests

`tests/test_players.py` and `tests/test_duel_registry.py`. Cover:

- names: stripping; 1 and 20 characters accepted; 0, 21, spaces only, non-strings, a newline inside, a lone U+200D refused; accents and a joined emoji accepted;
- two players with one name get different ids and tokens; `authenticate` with good and bad tokens;
- a full duel to a finish, with `secrets` `None` in every earlier snapshot and both secrets present after;
- the lobby losing a duel once joined;
- `UnknownDuel`, and `NotInDuel` from `get` by an outsider;
- an old snapshot staying unchanged;
- many players joining one duel at once: exactly one succeeds;
- many threads making the same player's guess at once: exactly one succeeds.

## Done when

`python3 -m unittest` passes from the repository root.
