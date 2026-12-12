# M1-02: game store and API layer

## Context

Code Duel is a Mastermind-style practice game for children. We are building the HTTP contract in
`CONTRACT-M1.md`; see also `PLAN-M1.md`. Python 3.9 or later, **standard library only**.

This ticket needs M1-01, which provides:

- `codeduel/rules.py`: `COLOURS`, `CODE_LENGTH` (4), `MAX_GUESSES` (8), `InvalidGuess` (its message
  is child-facing), `parse_guess(raw) -> tuple` (validates and lower-cases),
  `score(secret, guess)`, `random_secret()`.
- `codeduel/game.py`: `IN_PROGRESS`, `WON`, `LOST`, `GameFinished`,
  `Game(game_id, secret, max_guesses)` with `id`, `secret`, `max_guesses`, `history` (list of
  `(guess, Feedback(exact, partial))`), `status`, `guesses_left`, `add_guess(guess) -> Feedback`.

This ticket turns a method, path and body into a status and a dict. It opens **no sockets**; M1-03
adds the HTTP server.

## `codeduel/store.py`

```python
class GameStore:
    def __init__(self, secret_factory=rules.random_secret)
    def create(self) -> Game              # new unique id, e.g. uuid4().hex
    def open(self, game_id)               # context manager: yields Game or None
```

Games are kept in a dict. The server will call this from many threads. A single `threading.Lock`
protects the dict and is **held for the whole `with store.open(...)` block**, so that checking,
guessing and building the response happen as one step. A plain `Lock` is not re-entrant, so do not
call the store from inside that block.

## `codeduel/api.py`

```python
class Api:
    def __init__(self, store)
    def handle(self, method: str, path: str, body: bytes) -> tuple  # (status int, payload dict)
```

`path` may include a query string, which is ignored.

| Request | Success |
|---|---|
| `GET /health` | 200 `{"status": "ok"}` |
| `POST /games` | 201 game view |
| `GET /games/{id}` | 200 game view |
| `POST /games/{id}/guesses` | 200 guess view |

Game view:

```json
{"id": "...", "status": "in_progress", "maxGuesses": 8, "guessesLeft": 8,
 "guesses": [{"guess": ["red","blue","green","yellow"], "feedback": {"exact": 1, "partial": 2}}]}
```

Guess view (feedback for the guess just made):

```json
{"feedback": {"exact": 1, "partial": 2}, "status": "in_progress", "guessesLeft": 7}
```

**Secret rule:** both views have `"secret": [4 colours]` whenever status is `won` or `lost`, and
have no `secret` key at all while `in_progress`. This applies to the guess that ends the game.

All colours sent back are lower case.

`POST /games` ignores its body (the contract allows empty or `{}`).

The guess body is `{"guess": [...]}`; extra keys are ignored.

### Errors, all shaped `{"error": "<message>"}`

Check a guess request in this order:

1. Unknown game: 404 `We can't find that game.`
2. Game already won or lost: 409 `This game is over. Start a new one to keep playing.` (even if the
   body is bad)
3. Body is not a JSON object: 400 `We couldn't read your guess. Please try again.` This covers
   empty, malformed, non-UTF-8 and very deeply nested bodies (`json.loads` can raise `ValueError`
   or `RecursionError`).
4. Invalid or missing `guess`: 400 with the `InvalidGuess` message (pass `None` if the key is
   missing).

A rejected request never uses up a turn.

Other cases: `GET` of an unknown game is the same 404. An unknown path is 404
`We can't find that page.` (including trailing slashes). A known path with the wrong method is 405
`You can't do that here.`

## Tests and acceptance

`tests/test_api.py`, using `GameStore(secret_factory=lambda: ("red","blue","green","yellow"))`.
`python3 -m unittest discover` passes, covering:

- each route and its exact set of response keys
- win and loss, with `secret` present in both views afterwards and absent before
- every error above, with `guessesLeft` unchanged after a 400
- mixed-case input returned in lower case
- two games that do not affect each other
- many threads guessing on one game: exactly 8 get 200 and the rest get 409 (use guesses that do
  not win)
