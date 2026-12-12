# M2-02: duel state and duel store

## Context

Code Duel is a Mastermind-style code-breaking game for children (see `BRIEF.md`). Milestone 2 adds
duels: one child (the host) opens a duel, another joins, each sets a secret code, and they take
turns guessing the other's code (`M2.md`, `CONTRACT-M2.md`, `PLAN-M2.md`). This ticket is the
second of three: the duel itself, in memory. No HTTP.

Python 3.9 or later, standard library only.

Already in the repository:

- `codeduel/rules.py`: `MAX_GUESSES` (8), `CODE_LENGTH` (4), `score(secret, guess)` returning
  `Feedback(exact, partial)`.
- `codeduel/game.py`: `Turn(guess, feedback)`, a frozen dataclass. Reuse it.
- `codeduel/players.py` (from M2-01): `Player(id, name)`, a frozen dataclass.

## Build

`codeduel/duel.py`, `codeduel/duel_store.py`, `tests/test_duel.py`, `tests/test_duel_store.py`.
The next ticket uses exactly these names.

### `codeduel/duel.py`

```python
WAITING, SETUP, IN_PROGRESS, FINISHED = "waiting", "setup", "in_progress", "finished"

class DuelConflict(Exception): ...   # str(error) is a message fit to return to a client

@dataclass(frozen=True)
class PlayerView:
    id: str
    name: str
    secret_set: bool
    turns: tuple                 # of game.Turn: this player's own guesses, oldest first
    secret: Optional[tuple]      # None until the duel is finished

@dataclass(frozen=True)
class DuelSnapshot:
    id: str
    status: str
    players: tuple               # of PlayerView, host first; one while waiting
    turn: Optional[str]          # player id; None unless in progress
    winner: Optional[str]        # player id; None unless finished with a winner
    draw: bool                   # True only if finished as a draw
    max_guesses: int
    def player(self, player_id) -> PlayerView: ...
    def guesses_left(self, player_id) -> int: ...

class Duel:
    def __init__(self, duel_id, host, max_guesses=MAX_GUESSES): ...
    def has_player(self, player_id) -> bool: ...
    def join(self, player) -> DuelSnapshot: ...
    def set_secret(self, player_id, code) -> DuelSnapshot: ...
    def guess(self, player_id, colours) -> DuelSnapshot: ...
    def snapshot(self) -> DuelSnapshot: ...
```

`set_secret` and `guess` receive an already validated tuple of 4 colours, and a `player_id` that is
in the duel (the caller checks with `has_player` first).

### Rules

| Action | `DuelConflict` when | Effect |
| --- | --- | --- |
| `join` | status is not `waiting`, or the player is the host | status `setup` |
| `set_secret` | status is not `setup`, or this player already set one | stores it; when both are set, status `in_progress` and `turn` is the **joiner** |
| `guess` | status is not `in_progress`, or it is not this player's turn | scored against the **other** player's secret, then as below |

A secret cannot be set while `waiting`, and can never be changed. A refused action changes nothing.

Turns and result (decided by the product owner):

- The joiner guesses first. A **round** is the joiner's guess then the host's.
- After the joiner's guess the turn always passes to the host, even if the joiner cracked the code.
  The duel is not finished yet: no winner, no secrets shown.
- After the host's guess, look at both players:
  - both have cracked the code (4 exact): finished, `draw`;
  - only one has: finished, that player is `winner`;
  - neither, and each has used 8 guesses: finished, `draw`;
  - otherwise the turn passes to the joiner.

So both players always get the same number of guesses. A finished duel has `turn=None`.

### Secrecy and threads

- Snapshots are the only way other code reads a duel. Every `PlayerView.secret` is `None` until the
  status is `finished`. Add no public secret attribute to `Duel`.
- A snapshot does not change when the duel moves on.
- The server is threaded. Each `Duel` has a `threading.Lock`; each action checks, changes and
  builds its snapshot under one hold. The lock is not re-entrant.

### `codeduel/duel_store.py`

```python
class DuelStore:
    def create(self, host) -> Duel: ...
    def get(self, duel_id) -> Optional[Duel]: ...
    def waiting(self) -> list: ...    # DuelSnapshot of each waiting duel, oldest first
```

Ids are `uuid.uuid4().hex`. The dictionary has its own lock; in `waiting`, copy the duels under it
and take the snapshots after releasing it. Duels are never removed. A player may host or play any
number at once.

## Tests

- Each status in order, with the right `turn`, `secret_set`, `winner`, `draw` in each.
- Every `DuelConflict` case in the table, checking the snapshot is unchanged afterwards.
- A guess is scored against the opponent's secret (give the two players different secrets).
- Joiner cracks, host misses: joiner wins, only after the host's guess.
- Joiner cracks, host cracks: draw. Joiner misses, host cracks: host wins.
- Joiner cracks on guess 8: host still gets guess 8.
- 8 misses each: draw, 0 left for both.
- No secrets in any snapshot before `finished`; both after.
- Many threads joining one duel: exactly one succeeds. Many threads guessing as the player whose
  turn it is: exactly one succeeds.
- Store: distinct ids, unknown id gives `None`, joined duels leave `waiting()`.

## Done when

`python3 -m unittest discover -s tests -t .` passes from the repository root.
(`tests/test_server.py` opens a local port and fails with `PermissionError` in a sandbox that
forbids that.)
