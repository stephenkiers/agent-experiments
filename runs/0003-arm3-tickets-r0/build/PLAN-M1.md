# Milestone 1 implementation plan: practice mode

Sources: `BRIEF.md`, `M1.md`, `CONTRACT-M1.md`, `ANSWERS.md`.

## Product rules

| Topic | Rule | Source |
|---|---|---|
| Code | 4 pegs from red, blue, green, yellow, orange, purple | M1 |
| Guess limit | 8 | answer 1 |
| Repeated colours | Allowed in secrets and guesses | answers 2, 3 |
| Repeating an earlier guess | Counts as a normal guess | our call (4) |
| Invalid guess | `400`, no guess used | answer 5 |
| Letter case | Any case accepted, always returned in lower case | answer 5 |
| Spaces around a colour name | Not trimmed, so invalid | our call (5) |
| Secret | Never while in progress. Always once won or lost, in the guess response and the game state | answer 6 |
| Error text | Short, plain sentences a child can read | our call (7) |
| Old games | Kept in memory until the server stops | our call (8) |

## Design

Python 3.9 or later, standard library only. Each layer imports only from layers below it.

```
run.sh -> codeduel/__main__.py   read PORT, start the server
          codeduel/server.py     HTTP transport: sockets, headers, body bytes, JSON out
          codeduel/api.py        routes, request decoding, response shapes, status codes
          codeduel/store.py      games in memory, locking
          codeduel/game.py       one game: turns, status, guess limit
          codeduel/rules.py      colours, secret, validation, scoring (pure)
tests/                           unittest, run with: python3 -m unittest
```

### How the modules talk

- `server` calls `api.handle(store, method, path, body) -> (status, payload)`. It knows nothing about games.
- `api` calls `store.create()` and `with store.open(game_id) as game:`, then `game.submit(raw_guess)`. It builds the response while the lock is held.
- `game` calls `rules.parse_guess` and `rules.score`.
- Errors travel as exceptions, and only `api` turns them into status codes: `GameNotFound` -> 404, `GameFinished` -> 409, `InvalidGuess` -> 400.

### Interfaces

```python
# rules.py
COLOURS: tuple          # ("red", "blue", "green", "yellow", "orange", "purple")
CODE_LENGTH = 4
MAX_GUESSES = 8
class InvalidGuess(ValueError)          # str(exc) is shown to the child
Feedback(exact: int, partial: int)      # named tuple
new_secret() -> tuple
parse_guess(value: object) -> tuple     # lower-cases; raises InvalidGuess
score(secret, guess) -> Feedback

# game.py
class GameFinished(Exception)
Turn(guess: tuple, feedback: Feedback)
Game(game_id, secret, max_guesses=MAX_GUESSES)
  .id .secret .max_guesses .turns .status .guesses_left .finished
  .submit(raw_guess) -> Turn            # GameFinished is checked before validity

# store.py
class GameNotFound(Exception)
GameStore(new_secret=rules.new_secret)
  .create() -> Game
  .open(game_id)                        # context manager yielding Game, under the lock

# api.py
handle(store, method: str, path: str, body: bytes) -> (int, dict)

# server.py
make_server(port, store=None, host="0.0.0.0") -> ThreadingHTTPServer
```

### Choices and reasons

- **Threaded server, one lock in the store.** Many games run at once, and two simultaneous guesses on one game must not pass the guess limit. The work under the lock is tiny, so per-game locks are not worth it.
- **Status is derived** from the turns and never stored, so it cannot disagree with them.
- **Routing is separate from sockets**, so the contract is testable without a port.
- **The secret source is injected** into `GameStore`, so tests can fix the secret. There is no environment variable or endpoint that reveals or sets it.
- **No database or repository abstraction.** Later rounds are unknown. `GameStore` is the single place to change if games must be persisted.

### Behaviour the contract leaves open

- Check order for a guess: unknown game (404), finished game (409), invalid guess (400).
- Malformed JSON, a non-object body or a missing `guess` is an invalid guess. Extra fields are ignored.
- `POST /games` ignores its body.
- An unknown path or method is `404` with an `{"error": ...}` body.

## Steps, in order

| Ticket | Delivers | Depends on |
|---|---|---|
| `tickets/M1-01-game-rules.md` | `rules.py`, `game.py`, test setup | nothing |
| `tickets/M1-02-api.md` | `store.py`, `api.py` | M1-01 |
| `tickets/M1-03-http-server.md` | `server.py`, `__main__.py`, `run.sh`, end-to-end tests | M1-02 |

Milestone 1 is done when `PORT=<port> ./run.sh` serves every endpoint in `CONTRACT-M1.md` with the product rules above, and `python3 -m unittest` passes.

## Out of scope

A web page, player accounts, difficulty settings, two-player mode, persistence and expiry of old games.
