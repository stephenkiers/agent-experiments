# Plan: milestone 1, practice mode

## 1. Product decisions

| Topic | Decision | Source |
|---|---|---|
| Guess limit | 8 | product owner |
| Repeated colours | allowed in secrets and guesses | product owner |
| Letter case | any case accepted on input, always lower case in output | product owner |
| Invalid guess | rejected with `400`, does not use up a turn | product owner |
| Secret | never sent while in progress; always sent once won or lost, both in the guess response and in `GET /games/{id}` | product owner |
| Same guess sent again | counts as a new guess | our choice |
| Spaces around a colour (`" red "`) | invalid | our choice |
| How long games are kept | until the server stops | our choice |

The contract says a finished game "may" carry `secret`. The product owner's answer makes it required.

## 2. Design

Python 3 standard library only. The game rules know nothing about HTTP, and request handling can be tested without opening a socket.

```
run.sh
codeduel/
  __init__.py
  __main__.py   reads PORT and HOST, wires the parts together, serves
  rules.py      colours, code length, guess limit, parsing, scoring, secret generation
  game.py       one game: its state and its transitions
  store.py      all games in memory, thread safe
  api.py        routing, request validation, JSON shapes
  server.py     thin adapter from http.server to api
tests/
  test_rules.py  test_game.py  test_store.py  test_api.py  test_http.py
```

Dependencies point one way: `__main__` → `server` → `api` → `store` → `game` → `rules`. `__main__` also creates the store and the api object and passes them in.

### rules.py (pure, no state)

- `COLOURS = ("red", "blue", "green", "yellow", "orange", "purple")`, `CODE_LENGTH = 4`, `MAX_GUESSES = 8`. These are defined here only.
- `parse_code(value) -> tuple of colours`. Requires a list of exactly 4 strings, each a known colour after lower-casing. No trimming. Raises `InvalidGuess` with a readable message.
- `score(secret, guess) -> (exact, partial)`.
  - `exact` is the number of positions where the two match.
  - `partial` is the sum over colours of `min(count in secret, count in guess)`, minus `exact`. This handles repeated colours.
- `generate_secret()`: 4 independent picks with `secrets.choice`, so repeats can occur.

### game.py

- `Game` holds `id`, `secret`, `max_guesses` and a list of `(guess, feedback)` records.
- `status` and `guesses_left` are derived from that list and not stored, so they cannot disagree with it.
  - `won`: the last record has 4 exact.
  - `lost`: not won and no guesses left. A correct 8th guess is therefore `won`.
  - `in_progress`: otherwise.
- `submit(raw_guess)`: if the game is finished, raise `GameFinished`. Otherwise parse, score and append. Parsing happens before any change, so an invalid guess leaves the game untouched.

### store.py

- `GameStore(secret_factory=rules.generate_secret)`. Tests pass a factory that returns a known secret.
- `create()` makes a game with a `uuid4().hex` id.
- `locked(game_id)` is a context manager that yields the game while holding one store-wide lock, or raises `UnknownGame`.
- Every read and write of a game goes through it, including building the response. This stops two simultaneous guesses from both taking the last turn. One lock is enough because each operation is tiny.

### api.py

- `Api(store).handle(method, path, body_bytes) -> (status, dict)`.
- One function, `game_view`, decides whether `secret` appears. Both the guess response and the state response use it, so the secret rule lives in one place.
- Domain errors are turned into status codes here and nowhere else.

| Request | Success | Errors |
|---|---|---|
| `GET /health` | `200 {"status": "ok"}` | |
| `POST /games` | `201`: `id`, `status`, `maxGuesses`, `guessesLeft`, `guesses: []` | |
| `POST /games/{id}/guesses` | `200`: `feedback`, `status`, `guessesLeft`, plus `secret` if finished | `404`, `409`, `400` |
| `GET /games/{id}` | `200`: `id`, `status`, `maxGuesses`, `guessesLeft`, `guesses`, plus `secret` if finished | `404` |

Details:

- **Error order for a guess:** unknown game (`404`), then finished game (`409`), then bad body or guess (`400`). So a malformed body sent to a finished game gets `409`.
- **Bad bodies (`400`):** empty, not UTF-8, not JSON, nested too deeply to parse, not an object, or `guess` missing or wrong. Extra keys are ignored.
- **`POST /games`** ignores its body.
- **Other paths or methods:** `404` with `{"error": ...}`. A query string is ignored when routing.

### server.py

- `ThreadingHTTPServer`, so one slow client does not block the others. Raise `request_queue_size` from 5 to 128 to cope with bursts.
- Keep the handler's default HTTP/1.0 (one request per connection), which avoids leftover-body problems on reused connections.
- Read exactly `Content-Length` bytes, or none if the header is absent. Answer `400` without reading if it is not a non-negative integer, is over 64 KiB, or the request uses `Transfer-Encoding`.
- Set a 10 s socket timeout so stalled clients release their threads.
- Every response is JSON. Override `send_error` so the library's own errors (such as unsupported methods) are not HTML. An unexpected exception is logged and answered with `500 {"error": "internal error"}`.

### __main__.py and run.sh

- `run.sh` changes to its own directory and runs `exec python3 -m codeduel`, so it works from anywhere and signals reach the server. It must be executable.
- A missing or non-numeric `PORT` exits with a clear message.
- `HOST` defaults to `127.0.0.1`. If the outside checker runs on another machine or in a container, start with `HOST=0.0.0.0` or change the default.

## 3. One guess, end to end

1. `server` reads the body and calls `api.handle("POST", "/games/<id>/guesses", body)`.
2. `api` enters `store.locked(id)`.
3. `api` checks that the game is not finished, then decodes the JSON.
4. `game.submit` calls `rules.parse_code` and `rules.score`, then appends the record.
5. `api` builds the response while still holding the lock.
6. `server` writes the status and JSON.

## 4. Steps, in order

Each step includes its tests and ends with `python3 -m unittest discover -s tests` passing.

1. **Skeleton:** the package, the test folder, and a `.gitignore` for `__pycache__`.
2. **rules.py.** Tests:
   - all exact, all partial, nothing matching;
   - repeats: secret `red red blue green` with guess `red blue red red` gives 1 exact, 2 partial;
   - mixed case accepted and returned lower case;
   - rejected: wrong length, unknown colour, non-string, non-list, padded colour.
3. **game.py.** Tests: win early, win on the 8th guess, loss after 8, guess after finishing, invalid guess keeps the turn, repeated guess counts.
4. **store.py.** Tests: unknown id, separate games do not affect each other, and many threads guessing on one game record at most 8 guesses.
5. **api.py.** Tests for every row of the table, the error order, each kind of bad body, and `secret` being absent in progress and present after both a win and a loss, in both responses.
6. **server.py, `__main__.py`, `run.sh`.** Tests start the server on a free port and check a full game, JSON errors for unsupported methods, and bad `Content-Length`.
7. **Final check:** run `PORT=<port> ./run.sh` and walk through `CONTRACT-M1.md` with `curl`.

Steps 6 and 7 need permission to listen on a local port. If the sandbox refuses, report them as not run.

## 5. Left out on purpose

No database, web page, accounts, game expiry or configurable difficulty. Later rounds are unknown, so the plan only keeps the likely change points small: the constants in `rules.py`, and storage behind `GameStore`.

Memory grows with every game created, until restart. That is acceptable for this milestone, but would need limits before the server is exposed publicly.
