# M1-03: HTTP server, run.sh and end-to-end tests

## Context

Code Duel is a Mastermind-style practice game for children. The app is checked from outside, over
HTTP, against `CONTRACT-M1.md`. See also `BRIEF.md` and `PLAN-M1.md`. Python 3.9 or later,
**standard library only**.

This ticket needs M1-01 and M1-02, which provide:

- `codeduel.store.GameStore(secret_factory=...)`: thread-safe, in-memory games.
- `codeduel.api.Api(store).handle(method, path, body: bytes) -> (status, payload_dict)`: all
  routing, validation and game errors, including 404 and 405.

This ticket only puts HTTP around `Api`. Keep game logic out of the server.

## Deliverables

### `codeduel/server.py`

`make_server(port, api, host="0.0.0.0")` returns a `ThreadingHTTPServer` subclass that is not yet
serving, with `daemon_threads = True` and `request_queue_size = 128` (the default of 5 is too small
for many games at once).

The request handler (`BaseHTTPRequestHandler`):

- Passes `GET`, `POST`, `PUT`, `PATCH`, `DELETE` and `OPTIONS` to `api.handle`.
- Replies with a JSON body, `Content-Type: application/json` and a correct `Content-Length`.
- Keeps the default HTTP/1.0 (one request per connection).
- Sets `timeout = 10` so a stalled client cannot hold a thread for ever.
- Reads exactly `Content-Length` bytes. A missing header means an empty body.
- Rejects with 400 `{"error": "We couldn't read your guess. Please try again."}`, without calling
  the API: a non-numeric or negative `Content-Length`, a `Transfer-Encoding` header, or a body over
  10,000 bytes. For an oversized body, first read and discard it in chunks (up to 1 MB) so the
  client receives the reply instead of a connection reset.
- If `api.handle` raises, logs the traceback and replies 500
  `{"error": "Something went wrong. Please try again."}`.
- Overrides `send_error` so that errors raised by the standard library (unsupported method, bad
  request line) are also `{"error": ...}` JSON, not HTML. Send no body for `HEAD`.

### `codeduel/__main__.py`

Reads `PORT` from the environment, builds `GameStore`, `Api` and the server, and serves until
interrupted (Ctrl-C exits without a traceback). If `PORT` is missing or not a number, print a clear
message to stderr and exit non-zero.

### `run.sh` (repository root, executable: `chmod +x`)

```sh
#!/bin/sh
cd "$(dirname "$0")" || exit 1
exec python3 -m codeduel
```

### `README.md`

How to run (`PORT=8000 ./run.sh`) and test (`python3 -m unittest discover`). Note that games are
lost on restart.

## Tests and acceptance

`tests/test_server.py`: start `make_server(0, api, host="127.0.0.1")` in a thread, read the port
from `server.server_address`, call it with `http.client`, and shut it down afterwards. Inject a
fixed secret with `GameStore(secret_factory=...)`. Cover:

- health; create a game, make a wrong guess, win, `GET` shows history and secret; guess again (409)
- a game lost after 8 guesses
- 404 unknown game; 400 bad guess; 400 oversized body; `PUT /games` gives a JSON 405
- `HEAD /health` returns an error status with no body

Done when:

- `python3 -m unittest discover` passes.
- `PORT=8765 ./run.sh` starts, also when called from another directory, and every endpoint and
  error in `CONTRACT-M1.md` behaves as written when tried with `curl`.
