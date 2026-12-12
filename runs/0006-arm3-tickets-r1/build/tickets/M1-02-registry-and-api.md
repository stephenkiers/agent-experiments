# M1-02: game registry and API routes

Second of three tickets. Needs M1-01 (`codeduel/game.py`) to be in the repository.

## Context

Code Duel is a Mastermind-style game for children. Read `CONTRACT-M1.md`: it defines the routes and JSON shapes. `PLAN-M1.md` has the design and `ANSWERS.md` the product decisions. Python 3.9 or later, standard library only.

This ticket holds many games in memory and turns a request into a status and a dict. It opens no sockets; M1-03 does that.

`codeduel/game.py` provides `Game(secret)` with `.secret`, `.max_guesses`, `.turns` (each a `Turn(guess, feedback)`, `Feedback(exact, partial)`), `.status`, `.guesses_left`, `.guess(value)`; plus `random_secret()`, `IN_PROGRESS`, `InvalidGuess` and `GameOver`. `Game.guess` checks for a finished game before it validates.

## Build

### `codeduel/registry.py`

```python
class UnknownGame(Exception): ...

@dataclass(frozen=True)
class GameState:
    id: str
    status: str
    max_guesses: int
    guesses_left: int
    turns: tuple            # of Turn
    secret: tuple | None    # None while in progress

class GameRegistry:
    def __init__(self, secret_factory=random_secret)
    def create(self) -> GameState
    def get(self, game_id) -> GameState                  # UnknownGame
    def guess(self, game_id, value) -> tuple             # (Feedback, GameState); UnknownGame, GameOver, InvalidGuess
```

- For `X | None` on Python 3.9, add `from __future__ import annotations`.
- Ids are `uuid.uuid4().hex`.
- One `threading.Lock` covers every lookup, change and snapshot. The server will be threaded, and simultaneous guesses must not take a game past its limit.
- Keep every game until the process ends.

### `codeduel/api.py`

```python
def handle(registry, method: str, path: str, body: bytes) -> tuple   # (status int, JSON-ready dict)
```

`path` may carry a query string; ignore it. Match paths exactly (no trailing slash).

| Request | Success | Payload |
|---|---|---|
| `GET /health` | 200 | `{"status": "ok"}` |
| `POST /games` | 201 | `id`, `status`, `maxGuesses` (8), `guessesLeft`, `guesses` (`[]`) |
| `POST /games/{id}/guesses` | 200 | `feedback` (`exact`, `partial`), `status`, `guessesLeft` |
| `GET /games/{id}` | 200 | `id`, `status`, `maxGuesses`, `guessesLeft`, `guesses` (list of `{"guess", "feedback"}`) |

- Both the guess response and the game state include `"secret"` (a list) once the game is won or lost, and never before. While in progress the key is absent, not `null`.
- `POST /games` ignores its body completely, even if it is not JSON.
- The guess body is `{"guess": [...]}`. Extra keys are ignored. If the body is not valid UTF-8 JSON, is not an object, or has no `guess`, treat the value as `None` and still call `registry.guess`, so that the error order stays the same. Deeply nested JSON raises `RecursionError`; treat it as invalid too.
- Errors are `{"error": "<message>"}`: unknown game 404, finished game 409, invalid guess 400, in that order of precedence. Any other method or path is 404.
- Messages are short plain sentences for children, such as "We can't find that game."

## Tests

`tests/test_registry.py` and `tests/test_api.py`, with a fixed secret through `secret_factory`. Cover:

- each route's status and exact set of keys;
- a full win and a full loss, with `secret` absent before and present after, in both responses;
- mixed-case input coming back in lower case from `GET`;
- an invalid guess leaving `guessesLeft` unchanged;
- 404, 409 and 400, including a bad body sent to an unknown game (404) and to a finished game (409);
- two games not affecting each other;
- many threads guessing on one game: exactly 8 succeed.

## Done when

`python3 -m unittest` passes from the repository root.
