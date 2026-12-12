# Milestone 1 plan: practice mode

Sources: `BRIEF.md`, `M1.md`, `CONTRACT-M1.md`, `ANSWERS.md`.

## 1. Behaviour

### From the product owner

- A game allows **8 guesses**.
- Secrets and guesses may repeat colours.
- Colour names are accepted in any letter case and always returned in lower case.
- An invalid guess is rejected and does not use up a turn.
- The secret is never sent while a game is in progress. Once it is won or lost, it is always sent, both in the guess response and by `GET /games/{id}`.

### Decisions left to us

| Topic | Decision |
|---|---|
| Same guess sent again | It counts like any other guess. |
| Spaces around a colour (`" blue "`) | Invalid. Only letter case is forgiven. |
| Error messages | Short, plain sentences a child can read. |
| Game lifetime | Until the server restarts. No expiry and no limit. |

The answer to question 5 also contains two bare "No"s that don't map cleanly onto what was asked. This plan relies on its explicit statements (any letter case, lower case back, invalid guesses keep the turn) and treats surrounding spaces as our call.

### Gaps in the contract

| Case | Decision |
|---|---|
| Order of checks on a guess | Unknown game (404), then finished game (409), then invalid guess (400). |
| Body is not JSON, not an object, or has no `guess` list | 400 |
| Guess does not have 4 items, or an item is not one of the 6 colour names | 400 |
| Extra fields in the body | Ignored. |
| Body of `POST /games` | Read and ignored. |
| `secret` while in progress | The key is left out, not set to `null`. |
| Unknown path | 404 |
| Known path, wrong method | 405 |
| Query string | Ignored for routing. |

Every error, including those `http.server` raises itself, has the body `{"error": "<message>"}`.

## 2. Design

### Files

```
run.sh               starts the server
codeduel/
  __init__.py
  __main__.py        reads PORT, builds the store and server, serves
  rules.py           colours, limits, secret generation, guess parsing, scoring
  game.py            one game's state and its transitions
  store.py           in-memory games and locking
  api.py             routes, request checking, response JSON
  server.py          HTTP transport on http.server
tests/
  test_rules.py
  test_game.py
  test_api.py
  test_server.py
.gitignore           __pycache__/
README.md            how to run and test
```

### Dependencies

```
__main__ -> server -> api -> store -> game -> rules
```

Arrows point from a module to what it uses. `api` also uses `game` and `rules` for their types and errors. Nothing imports upwards. Only `server` knows about HTTP connections, and only `api` knows the JSON field names.

### `rules.py` (pure functions, no state)

- `COLOURS`, `CODE_LENGTH = 4`, `MAX_GUESSES = 8`
- `new_secret()` returns a tuple of 4 colours, each picked independently with `secrets.choice`.
- `parse_guess(value)` takes the decoded `guess` value and returns a tuple of lower-case colours, or raises `InvalidGuess(message)`. It checks that the value is a list, has the right length, and that every item is a string naming a colour.
- `score(secret, guess)` returns `(exact, partial)`.
  - `exact` is the number of positions that match.
  - `partial` is the sum over colours of `min(count in secret, count in guess)`, minus `exact`. This handles repeated colours without counting any peg twice.

### `game.py`

`Game(id, secret, max_guesses)` holds the history of `(guess, feedback)` pairs.

- `guesses_left` and `status` are derived from the history, so they cannot disagree with it. Status is `won` if the last guess was all exact, `lost` if no guesses are left, otherwise `in_progress`. A correct 8th guess is `won`.
- `make_guess(raw)` raises `GameFinished` if the game is over, then parses, scores and appends. A parse error leaves the game unchanged.

The secret and the limit are passed to the constructor, so tests can choose them.

### `store.py`

`GameStore` holds a dict of games and one `threading.Lock`.

- `create()` makes a game with a random `uuid4().hex` id and a new secret.
- `locked(game_id)` is a context manager that yields the game while holding the lock, or raises `UnknownGame`.

Guesses and reads both go through `locked`, so two simultaneous guesses cannot both take the last turn, and a response never shows a half-applied guess. One lock for all games is enough because the work inside it is tiny. No network reading or writing happens while it is held.

This is the only module that knows games live in memory.

### `api.py`

`handle(store, method, path, body: bytes)` returns `(status, payload_dict)`. It opens no sockets, so the whole contract can be tested by calling it directly.

It routes these four requests and turns domain errors into statuses:

| Request | Success | Errors |
|---|---|---|
| `GET /health` | 200 `{"status": "ok"}` | |
| `POST /games` | 201 game view | |
| `POST /games/{id}/guesses` | 200 `feedback`, `status`, `guessesLeft`, and `secret` if finished | 404, 409, 400 |
| `GET /games/{id}` | 200 game view | 404 |

A game view is `id`, `status`, `maxGuesses`, `guessesLeft`, `guesses`, and `secret` if finished. One helper adds `secret` for both response types, so the rule about revealing it lives in one place.

The body is decoded inside `api`, but a decoding failure is reported only after the 404 and 409 checks, to keep the order above.

### `server.py` and `__main__.py`

- `ThreadingHTTPServer`, so a slow client does not block other players. Raise `request_queue_size` from the default of 5 to 128.
- Keep the default HTTP/1.0, one request per connection. This avoids keep-alive framing bugs.
- Read the body according to `Content-Length`. A missing header means an empty body. A non-numeric or negative value, or one over 10 KB, gets a 400 without reading the body.
- Set a socket timeout of 10 seconds, so an incomplete request cannot hold a thread for good.
- Override `send_error` so the built-in errors are JSON too. Send `Content-Type: application/json` and `Content-Length`.
- Map `GET`, `POST`, `PUT`, `PATCH` and `DELETE` to the same method, so wrong methods reach `api` and get 404 or 405.
- An unexpected exception is logged and answered with a 500 JSON error.
- Listen on `0.0.0.0`, because the app is checked from outside. Port comes from `PORT`, or 8000 if unset.

`run.sh` changes to its own directory and then `exec`s `python3 -m codeduel`, so it works from anywhere and signals reach Python. It must be executable.

## 3. Steps, in order

Each step ends with `python3 -m unittest` passing.

1. **Skeleton:** package, `tests/`, `.gitignore`.
2. **Rules:** `rules.py` and `test_rules.py`. Scoring cases (R red, B blue, G green, Y yellow):

   | Secret | Guess | Exact, partial |
   |---|---|---|
   | R B G Y | R B G Y | 4, 0 |
   | R B G Y | Y G B R | 0, 4 |
   | R R B G | R B R R | 1, 2 |
   | R B B B | B R R R | 0, 2 |
   | R B B G | B B B B | 2, 0 |

   Also test mixed case, surrounding spaces, wrong length, non-strings and a non-list.
3. **Game:** `game.py` and `test_game.py`. Cover a win, a loss after 8 guesses, a win on the 8th, a guess after the end, an invalid guess keeping the turn, and a repeated guess counting.
4. **Store and API:** `store.py`, `api.py` and `test_api.py`. Cover every row of both tables in this plan's API and contract-gap sections that `api` owns. Also check that `secret` is absent during play and present in both responses afterwards, that two games stay independent, and that simultaneous guesses on one game never accept more than 8.
5. **Transport:** `server.py`, `__main__.py`, `run.sh` and `test_server.py`. Start the server on a free port and check one full game, a bad `Content-Length`, and an unsupported method returning JSON.
6. **End-to-end check:** run `PORT=<port> ./run.sh` and walk through `CONTRACT-M1.md` with real requests.
7. **Wrap up:** `README.md`, then reread the contract and `ANSWERS.md` against the behaviour.

Steps 5 and 6 need to open a local port. If the sandbox refuses (`Operation not permitted`), they have to be run outside it, or with `sandbox.network.allowLocalBinding: true`, and until then they count as not verified.

## 4. Deliberately left out

Later milestones are unknown, so there is no persistence interface, player model, configurable difficulty or web page. The likely change points are already separate: game rules in `rules.py` and `game.py`, storage in `store.py`, and the wire format in `api.py`.
