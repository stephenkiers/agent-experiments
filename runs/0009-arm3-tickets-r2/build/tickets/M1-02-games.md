# M1-02: game state and store

## Context

Code Duel is a Mastermind-style code-breaking game for children (see `BRIEF.md`). Milestone 1 is a
single-player practice mode served over HTTP (`PLAN-M1.md`). This ticket is the second of three:
the state of each game, kept in memory. No HTTP.

Python 3.9 or later, standard library only.

Already in the repository, from M1-01, in `codeduel/rules.py`: `MAX_GUESSES` (8), `make_secret()`
returning a tuple of 4 colours, and `score(secret, guess)` returning `Feedback(exact, partial)`.

## Build

`codeduel/game.py`, `codeduel/store.py`, `tests/test_game.py`, `tests/test_store.py`.

The next ticket (HTTP) uses exactly these names.

### `codeduel/game.py`

```python
IN_PROGRESS, WON, LOST = "in_progress", "won", "lost"

class GameFinished(Exception): ...

@dataclass(frozen=True)
class Turn:
    guess: tuple            # 4 colours
    feedback: Feedback

@dataclass(frozen=True)
class Snapshot:
    id: str
    status: str
    max_guesses: int
    turns: tuple            # of Turn, oldest first
    secret: Optional[tuple] # None while in progress
    # property guesses_left -> int: max_guesses - len(turns)

class Game:
    def __init__(self, game_id, secret, max_guesses=MAX_GUESSES): ...
    def guess(self, colours) -> Snapshot: ...
    def snapshot(self) -> Snapshot: ...
```

Behaviour:

- `guess` receives an already validated tuple of 4 lower-case colours. Validation is not its job.
- A guess with 4 exact makes the game `won`, including on the last turn.
- Otherwise, using the last turn makes it `lost`.
- `guess` on a finished game raises `GameFinished` and changes nothing.
- Repeating an earlier guess is allowed and uses a turn.
- `guesses_left` is the number of unused turns, so a game won on turn 3 of 8 has 5 left.
- `Snapshot.secret` is `None` while the game is in progress, and the secret once it is won or lost.
  This is the only way other code reads the secret, so do not add a public `secret` attribute on
  `Game`.
- A snapshot does not change when the game moves on.
- The server is threaded. Each `Game` holds a `threading.Lock`; `guess` does the finished check,
  the append and the building of its snapshot while holding it, and `snapshot` takes it too.
  `threading.Lock` is not re-entrant, so `guess` must not call the locking `snapshot` while holding
  it.

### `codeduel/store.py`

```python
class GameStore:
    def __init__(self, new_secret=rules.make_secret): ...  # tests pass a fixed secret
    def create(self) -> Game: ...
    def get(self, game_id) -> Optional[Game]: ...          # None if unknown
```

Ids are `uuid.uuid4().hex`. Access to the dictionary is protected by a lock. Games are never
removed; they last until the process ends.

## Tests

- A new game: `in_progress`, 8 left, no turns, `secret` is `None`.
- A wrong guess: one turn recorded with correct feedback, 7 left, `secret` still `None`.
- Win on turn 1 and on turn 8: `won`, secret present.
- 8 wrong guesses: `lost`, 0 left, secret present.
- Guess after win and after loss: `GameFinished`, turns unchanged.
- An earlier snapshot is unchanged after another guess.
- Many threads guessing wrongly on one game: exactly 8 succeed, the rest raise `GameFinished`.
- Store: `create` gives distinct ids, `get` returns the same object, unknown id gives `None`, and
  two games do not affect each other.

## Done when

`python3 -m unittest discover -s tests -t .` passes from the repository root.
