# Milestone 1 plan: practice mode

One player guesses a secret code chosen by the computer. We build the HTTP server in
`CONTRACT-M1.md`, in Python 3 (3.9 or later), standard library only, with state in memory.

## Product decisions

From the product owner (`ANSWERS.md`):

- A game has **8** guesses.
- Secrets and guesses may repeat colours.
- The secret is never sent while a game is in progress. It is always sent once the game is won or
  lost, in both the guess response and `GET /games/{id}`.
- An invalid guess is rejected and does not use up a turn.
- Colour names are accepted in any letter case and always sent back in lower case.

Left to us, decided here:

- Colour names are not trimmed: `" red"` is invalid.
- Sending an earlier guess again is allowed and counts as a normal guess.
- Error messages are short, plain sentences a child can read.

## Design

```
run.sh -> codeduel/__main__.py   reads PORT, wires the parts, serves forever
            codeduel/server.py   HTTP: sockets, headers, body limits, JSON out
            codeduel/api.py      routes, request validation, response shapes
            codeduel/store.py    games in memory, locking
            codeduel/game.py     one game: history, status, turns
            codeduel/rules.py    colours, parsing, scoring, secrets
```

Each module calls only modules below it (`__main__` wires them). This keeps likely later changes in
one place: new rules in `rules.py`/`game.py`, persistence behind `store.py`, new endpoints in
`api.py`. We add no abstractions for features that are not yet known.

### Interfaces

```python
# rules.py
COLOURS = ("red", "blue", "green", "yellow", "orange", "purple")
CODE_LENGTH = 4
MAX_GUESSES = 8
class InvalidGuess(ValueError)          # str(error) is the child-facing message
Feedback = namedtuple("Feedback", "exact partial")
parse_guess(raw: object) -> tuple       # lower-cased colours, or raises InvalidGuess
score(secret: tuple, guess: tuple) -> Feedback
random_secret() -> tuple

# game.py
IN_PROGRESS, WON, LOST = "in_progress", "won", "lost"
class GameFinished(Exception)
class Game:
    __init__(game_id: str, secret: tuple, max_guesses: int = MAX_GUESSES)
    id, secret, max_guesses
    history                             # list of (guess tuple, Feedback)
    status, guesses_left                # derived from history
    add_guess(guess: tuple) -> Feedback # raises GameFinished

# store.py
class GameStore:
    __init__(secret_factory=rules.random_secret)
    create() -> Game
    open(game_id: str)                  # context manager: yields Game or None, holding the lock

# api.py
class Api:
    __init__(store: GameStore)
    handle(method: str, path: str, body: bytes) -> (status: int, payload: dict)

# server.py
make_server(port: int, api: Api, host: str = "0.0.0.0") -> ThreadingHTTPServer
```

### Behaviour that spans modules

- **Scoring:** `exact` counts matching positions. `partial` is the sum over colours of
  `min(count in secret, count in guess)`, minus `exact`.
- **Check order for a guess:** unknown game (404), then finished game (409), then invalid guess
  (400). A bad guess on a finished game is therefore a 409.
- **Concurrency:** the server is threaded. One lock in the store covers lookup, checks, the change
  and building the response, so parallel guesses cannot take a game past 8 turns. One global lock
  is enough because each operation is tiny. No network I/O happens under it.
- **Secrecy:** only the view functions in `api.py` put the secret into a response, and only when the
  status is not `in_progress`.
- **Testing:** `secret_factory` lets tests fix the secret. `Api.handle` is testable without sockets.

## Steps, in order

1. Rules and game logic, with unit tests (`tickets/M1-01-game-rules.md`).
2. Store and API, tested in process (`tickets/M1-02-store-and-api.md`).
3. HTTP server, `run.sh`, end-to-end tests over a real port
   (`tickets/M1-03-http-server.md`).

Milestone 1 is done when `python3 -m unittest discover` passes and every item in
`CONTRACT-M1.md` works against `PORT=<port> ./run.sh`.

## Out of scope

Persistence, expiry of old games (memory grows until restart), accounts, a web page, two players.
