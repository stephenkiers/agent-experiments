# M1-03: HTTP server

## Context

Code Duel is a Mastermind-style code-breaking game for children (see `BRIEF.md`). This ticket is
the last of three for milestone 1 (`PLAN-M1.md`): serve the practice game as described in
`CONTRACT-M1.md`. The app is checked from outside, over HTTP, against that file.

Python 3.9 or later, standard library only.

Already in the repository:

- `codeduel/rules.py`: `parse_guess(value)` returns a tuple of 4 lower-case colours or raises
  `InvalidGuess`, whose message can be returned to the client.
- `codeduel/game.py`: `Game.guess(colours)` and `Game.snapshot()` return a `Snapshot` with `id`,
  `status`, `max_guesses`, `guesses_left`, `turns` (each with `guess` and `feedback.exact` /
  `feedback.partial`) and `secret` (`None` while in progress). `guess` raises `GameFinished`.
- `codeduel/store.py`: `GameStore(new_secret=...)` with `create()` and `get(id)` (`None` if
  unknown).

## Build

`codeduel/api.py`, `codeduel/server.py`, `codeduel/__main__.py`, `run.sh`, `tests/test_api.py`,
`tests/test_server.py`.

### `codeduel/api.py`

`handle(store, method, path, body: bytes) -> (status_code, dict)`. No sockets here.

Ignore any query string. Ids are a single non-empty path segment.

| Request | Response |
| --- | --- |
| `GET /health` | `200 {"status": "ok"}` |
| `POST /games` | `201` game state. The body is ignored. |
| `GET /games/{id}` | `200` game state |
| `POST /games/{id}/guesses` | `200` guess result |
| anything else | `404 {"error": "not found"}` |

Game state:

```json
{"id": "...", "status": "...", "maxGuesses": 8, "guessesLeft": 8,
 "guesses": [{"guess": ["red","blue","green","yellow"], "feedback": {"exact": 1, "partial": 2}}]}
```

Guess result (feedback of the guess just made):

```json
{"feedback": {"exact": 1, "partial": 2}, "status": "in_progress", "guessesLeft": 7}
```

Both include `"secret": [...]` when `snapshot.secret` is not `None`, and omit the key otherwise.
The product owner requires the secret in both responses once a game is won or lost, and never
before (`ANSWERS.md`).

Errors are `{"error": "<short plain English>"}`. For a guess, check in this order:

1. Unknown game: `404`.
2. `400` if the body is not UTF-8 JSON (catch `ValueError` and `RecursionError`), is not an object,
   has no `guess` key, or `parse_guess` rejects the value. Other keys are ignored.
3. `GameFinished`: `409`.

A rejected guess does not use a turn.

### `codeduel/server.py`

A `ThreadingHTTPServer` subclass with `request_queue_size = 128`, and a
`BaseHTTPRequestHandler` that passes `GET` and `POST` to `api.handle`. One `GameStore` is shared by
all requests. Provide `create_server(port, store) -> server`, bound to `127.0.0.1`.

- Every response is JSON with `Content-Type: application/json` and `Content-Length`.
- Override `send_error` so that errors produced by the standard library (for example `501` for
  `PUT`) are JSON `{"error": ...}` too, not HTML.
- Read `Content-Length` bytes of body; no header means an empty body.
- Answer `400` without reading the body if `Content-Length` is not a non-negative integer or is
  over 10,000, or if `Transfer-Encoding` is present.
- Keep the default `protocol_version` (HTTP/1.0, one request per connection).
- Set the handler `timeout = 30` so a stalled client does not hold a thread for ever.

### `codeduel/__main__.py` and `run.sh`

`__main__` reads `PORT` from the environment, exits non-zero with a clear message if it is missing
or not a number, and calls `serve_forever()`. Ctrl-C exits without a traceback.

`run.sh`, committed as executable (`chmod +x`), must work when called from any directory:

```sh
#!/bin/sh
cd "$(dirname "$0")" && exec python3 -m codeduel
```

## Tests

`test_api.py`, calling `handle` with `GameStore(new_secret=lambda: ("red","blue","green","yellow"))`:

- Create (empty body and `{}`), guess, get: exact response keys and values.
- Win and loss: secret present in the guess result and in the game state. In progress: absent from
  create, guess and get.
- Mixed-case guess is accepted and comes back lower-case.
- Each `400` case leaves `guessesLeft` unchanged.
- `404` for unknown game (get and guess, even with a bad body) and unknown path.
- `409` after a win and after a loss.

`test_server.py`: start `create_server(0, store)` in a thread and check over HTTP health, create,
guess, get, a JSON `400`, a JSON `501` for `PUT`, and an oversized `Content-Length`.

## Done when

- `python3 -m unittest discover -s tests -t .` passes from the repository root.
- `PORT=8000 ./run.sh` starts the server and `curl` can play a game as in `CONTRACT-M1.md`.
