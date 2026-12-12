# Milestone 1 plan: practice mode

Sources: `BRIEF.md`, `M1.md`, `CONTRACT-M1.md`, `ANSWERS.md`.

## 1. Behaviour

### From the product owner
| Topic | Rule |
|---|---|
| Guess limit | 8 |
| Repeated colours | Allowed in both secrets and guesses |
| Invalid guess | Rejected; no turn used |
| Letter case | Any case accepted; output is always lower case |
| Secret | Never shown while in progress. Always shown once won or lost, by both the guess response and `GET /games/{id}` |

The contract says a finished game "may" carry `secret`. The product owner's answer makes it required.

### Decided by us (left to our call)
- Colour names with extra spaces (`" red "`) are invalid.
- Error messages are short, plain English that a child can read, e.g. `"A guess needs exactly 4 colours."`
- No browser page in this milestone; HTTP server only.
- Games are kept in memory until the server restarts. Nothing expires them.

## 2. Design

Python 3 standard library only. Game logic knows nothing about HTTP, and HTTP code knows nothing about scoring.

```
run.sh
codeduel/
  __init__.py
  __main__.py   read PORT, build the store, start the server
  rules.py      constants, guess validation, scoring (pure functions)
  game.py       one game: state, lock, turn and status logic
  store.py      all games, looked up by id
  api.py        routes, request checks, JSON shapes (no sockets)
  server.py     http.server adapter: bytes in, bytes out
tests/
  test_rules.py  test_game.py  test_api.py  test_server.py
```

Dependencies point one way: `__main__` → `server` → `api` → `store` → `game` → `rules`.

### `rules.py`
- `COLOURS = ("red", "blue", "green", "yellow", "orange", "purple")`, `CODE_LENGTH = 4`, `MAX_GUESSES = 8`.
- `parse_guess(value) -> tuple[str, ...]`: requires a list of exactly 4 strings, each a known colour after `.lower()`. Raises `InvalidGuess(message)`.
- `score(secret, guess) -> (exact, partial)`: `exact` counts matching positions. `partial` is `sum((Counter(secret) & Counter(guess)).values()) - exact`. This handles repeats without counting a peg twice.
- `new_secret()`: 4 independent `secrets.choice(COLOURS)` calls.

### `game.py`
- `Game(secret)`: the secret is a constructor argument, so tests can fix it.
- `GameState`: frozen dataclass with `id`, `status`, `max_guesses`, `guesses` (tuple of guess and feedback pairs), `secret`, and a `guesses_left` property.
- `Game.make_guess(raw) -> GameState`: under the game's lock,
  1. if finished, raise `GameFinished`;
  2. `parse_guess(raw)` (raises before anything changes);
  3. score and record it;
  4. set `won` if 4 exact, else `lost` if no guesses are left, else `in_progress`;
  5. return the new state.
- `Game.state() -> GameState`: a copy taken under the same lock.

The lock stops two simultaneous guesses from both taking the last turn, and stops a read from seeing a half-updated game.

### `store.py`
`GameStore.create() -> Game` and `GameStore.get(id) -> Game` (raises `UnknownGame`). A dict guarded by a lock; ids are `uuid4().hex`. This is the one place to change if a later round needs saved games.

### `api.py`
`handle(store, method, path, body: bytes) -> (status_code, dict)`. It maps exceptions to status codes and builds every response. One function, `game_view(state)`, adds `secret` only when the status is not `in_progress`; the guess response uses the same rule.

| Request | Success | Body |
|---|---|---|
| `GET /health` | 200 | `{"status": "ok"}` |
| `POST /games` | 201 | `id`, `status`, `maxGuesses`, `guessesLeft`, `guesses` |
| `POST /games/{id}/guesses` | 200 | `feedback`, `status`, `guessesLeft`, plus `secret` if finished |
| `GET /games/{id}` | 200 | as for `POST /games`, plus `secret` if finished |

Errors are always `{"error": "<message>"}`:

| Case | Code |
|---|---|
| Unknown game or unknown path | 404 |
| Guess on a finished game | 409 |
| Body not valid UTF-8 JSON, not an object, or `guess` missing or invalid | 400 |
| Known path, wrong method | 405 |
| Unexpected exception (logged; no details sent) | 500 |

- On a guess, checks run in this order: unknown game (404), body is a JSON object (400), finished (409), guess valid (400).
- `POST /games` accepts an empty body or any JSON object and ignores its fields. Anything else is 400.
- Catch `RecursionError` as well as `ValueError` when parsing, so deeply nested JSON gives 400.
- Ignore any query string when routing.

### `server.py` and `__main__.py`
- `ThreadingHTTPServer`, with `request_queue_size` raised from the default of 5 so bursts of players are not refused.
- Keep the default HTTP/1.0 (one request per connection), so unread body bytes cannot corrupt a later request.
- Set a handler `timeout` (10 s) so a stalled client cannot hold a thread for ever.
- Treat a missing `Content-Length` as an empty body. A non-numeric or negative value, or more than 4 KB, gets 400 without the body being read.
- Override `send_error` so the library's own errors (bad request line, unsupported method) are JSON, not HTML. Unsupported methods keep the library's 501.
- Listen on `0.0.0.0:$PORT`, so the outside check can reach it. There is no authentication, so others on the same network can reach it too. If `PORT` is missing or not a number, exit with a clear message.

### `run.sh`
Change to the script's own directory, then `exec python3 -m codeduel`. It must be executable.

### A guess, end to end
`server` reads the body → `api.handle` matches the route and finds the game in `store` → `game.make_guess` validates and scores through `rules` → `api` turns the returned `GameState` into JSON → `server` writes it.

## 3. Steps, in order

Each step ends with `python3 -m unittest` passing.

1. **Rules.** Write `rules.py` and `test_rules.py`. Cover all exact, all partial, no match, repeats in the secret only, in the guess only and in both (secret `red red blue green`, guess `red blue red red` gives 1 exact, 2 partial), mixed case, and each kind of invalid guess.
2. **Game.** Write `game.py` and `test_game.py`. Cover a win, a win on guess 8, a loss after 8, a guess after finishing, an invalid guess leaving the turn count unchanged, and concurrent guesses never recording more than 8.
3. **Store and API.** Write `store.py`, `api.py` and `test_api.py`, calling `handle` directly. Cover every row of both tables, the check order, and the secret being absent while in progress and present after a win and a loss in both responses.
4. **Server.** Write `server.py`, `__main__.py`, `run.sh` and `test_server.py`. The test starts a server on port 0 and plays a game over HTTP, including bad `Content-Length` and unsupported method cases.
5. **Contract check.** Start `PORT=<free port> ./run.sh` and walk through `CONTRACT-M1.md` with real requests, comparing field names and status codes. Add a `.gitignore` for `__pycache__/` and a short `README.md` saying how to run and test.

Steps 4 and 5 need permission to listen on a local port. If the build environment blocks that, report those checks as not run.

## 4. Not in this milestone
Saved games, a browser page, accounts, two-player modes, game expiry, and settings for code length or colours. The constants in `rules.py` and the `store` interface keep these changes local without building for them now.
