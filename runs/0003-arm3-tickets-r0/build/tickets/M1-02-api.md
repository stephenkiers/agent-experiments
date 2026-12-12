# M1-02: Game store and API handler

## Context

Code Duel is a Mastermind-style game for children aged 7 to 12 (`BRIEF.md`). Milestone 1 is practice mode against the computer (`M1.md`). The HTTP contract is `CONTRACT-M1.md` and the overall design is `PLAN-M1.md`.

M1-01 is done:

- `codeduel/rules.py`: `COLOURS`, `new_secret()`, `InvalidGuess` (its message is child-facing).
- `codeduel/game.py`: `Game(game_id, secret)` with `id`, `secret`, `max_guesses`, `turns` (each has `guess` and `feedback.exact` / `feedback.partial`), `status`, `guesses_left`, `finished`, and `submit(raw_guess) -> Turn`. `submit` raises `GameFinished` first, then `InvalidGuess`; an invalid guess uses no turn.

You build storage and request handling **without any sockets**. M1-03 puts an HTTP server in front of your `handle` function.

Constraints: Python 3.9 or later, standard library only.

## Deliverables

- `codeduel/store.py`
- `codeduel/api.py`
- `tests/test_store.py`, `tests/test_api.py`

## `codeduel/store.py`

```python
class GameNotFound(Exception): ...

class GameStore:
    def __init__(self, new_secret=rules.new_secret): ...
    def create(self) -> Game: ...            # id is uuid.uuid4().hex
    def open(self, game_id: str): ...        # context manager yielding the Game
```

- Games live in a dict and are never removed.
- One `threading.Lock` guards the store. `open` holds it for the whole `with` block, so two simultaneous guesses on one game cannot pass the guess limit. It must release the lock when the block raises.
- `open` raises `GameNotFound` for an unknown id.

## `codeduel/api.py`

```python
def handle(store, method: str, path: str, body: bytes) -> tuple:   # (status code, dict payload)
```

Ignore any query string in `path`. Match paths exactly (a trailing slash is unknown).

| Request | Success |
|---|---|
| `GET /health` | `200 {"status": "ok"}` |
| `POST /games` | `201` game state. The body is ignored |
| `GET /games/{id}` | `200` game state |
| `POST /games/{id}/guesses` | `200` guess result |

Game state:
```json
{"id": "...", "status": "in_progress", "maxGuesses": 8, "guessesLeft": 8,
 "guesses": [{"guess": ["red","blue","green","yellow"], "feedback": {"exact": 1, "partial": 2}}]}
```

Guess result (no `id`, no `guesses`):
```json
{"feedback": {"exact": 1, "partial": 2}, "status": "in_progress", "guessesLeft": 7}
```

**Secret rule:** both shapes must include `"secret": [..4 colours..]` whenever the status is `won` or `lost`, and must never include it (no key at all) while `in_progress`.

The guess request body is `{"guess": [...]}`. Extra fields are ignored. Pass `data.get("guess")` to `game.submit`. If the body is not valid JSON or not an object, pass `None`, so it is reported as an invalid guess through the same path. Bad bytes and very deeply nested JSON must not crash (`json.loads` can raise `ValueError` or `RecursionError`).

Errors are always `{"error": "<message>"}`:

| Case | Status | Message |
|---|---|---|
| unknown game | 404 | `We can't find that game.` |
| finished game | 409 | `This game is over. Start a new game to play again.` |
| invalid guess | 400 | the `InvalidGuess` message |
| any other path or method | 404 | `We can't find that page.` |

Precedence for a guess: 404, then 409, then 400. Build each response inside the `store.open` block, so it is a consistent snapshot.

## Acceptance criteria

`python3 -m unittest` passes, with tests that call `handle` directly and use `GameStore(new_secret=lambda: (...))` to fix the secret:

- Every row of both tables above, plus error precedence (bad body on an unknown game is 404; on a finished game is 409).
- `secret` is absent in progress and present after a win and after a loss, in both the guess result and the game state.
- A 400 leaves `guessesLeft` unchanged. Mixed-case input comes back in lower case.
- Two games are independent.
- Many threads guessing on one game at once produce exactly 8 successful results and 409 for the rest (with a secret none of them guesses).
