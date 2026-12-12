# M1-03: HTTP server and run script

## Context

Code Duel is a Mastermind-style game for children aged 7 to 12 (`BRIEF.md`). Milestone 1 is checked from outside, over HTTP, against `CONTRACT-M1.md`. The overall design is `PLAN-M1.md`.

M1-01 and M1-02 are done. All game behaviour already works through:

- `codeduel.api.handle(store, method, path, body: bytes) -> (status, dict)`: routing, validation, response shapes and error statuses.
- `codeduel.store.GameStore(new_secret=...)`: thread-safe in-memory games.

You add the network layer. It must contain no game logic.

Constraints: Python 3.9 or later, standard library only (`http.server`).

## Deliverables

- `codeduel/server.py`
- `codeduel/__main__.py`
- `run.sh` in the repository root, committed as executable
- `tests/test_server.py`
- `README.md`: how to run and test

## `codeduel/server.py`

```python
def make_server(port: int, store=None, host: str = "0.0.0.0") -> ThreadingHTTPServer: ...
```

- One `GameStore` per server, shared by all requests (create one if `store` is `None`).
- Every method (`GET`, `POST`, `PUT`, `PATCH`, `DELETE`, `OPTIONS`) goes to `api.handle`.
- Read the request body by `Content-Length` (missing means empty) **before** responding.
- Reply `400` with an error body, without calling `handle`, if `Content-Length` is not a non-negative integer or is over 10,000, or if `Transfer-Encoding` is present.
- Every response is JSON with `Content-Type: application/json` and `Content-Length`.
- Override `send_error` so the standard library's own errors (such as a malformed request line or an unknown method) are also `{"error": ...}`, not HTML.
- Set a handler `timeout` of about 10 seconds so a client that sends too little does not hold a thread forever.
- Keep the default HTTP/1.0 (one request per connection).
- Set `request_queue_size` to 128 (the default of 5 is too small for many players at once).
- An unexpected exception from `handle` gives `500 {"error": "Something went wrong. Please try again."}`, logs the traceback to stderr and leaves the server running.
- For transport errors use the message `That request didn't work. Please try again.`

## `codeduel/__main__.py` and `run.sh`

- `__main__` reads `PORT` from the environment, calls `make_server` and `serve_forever`. If `PORT` is missing or not a port number, print a clear message to stderr and exit non-zero. Ctrl-C exits without a traceback.
- `run.sh` must work from any current directory:

```sh
#!/bin/sh
cd "$(dirname "$0")" && exec python3 -m codeduel
```

`exec` matters: stopping the script must stop the server.

## Acceptance criteria

- `python3 -m unittest` passes. `tests/test_server.py` starts `make_server(0, store, host="127.0.0.1")` in a thread, reads the port from `server.server_address`, shuts it down afterwards, and covers over real HTTP:
  - health; create a game; a wrong guess; a winning guess (fixed secret); get the game state
  - `400`, `404` and `409` with JSON error bodies
  - an empty body and `{}` on `POST /games`
  - a bad or oversized `Content-Length`, and an unknown method, give JSON errors and the server keeps serving
- By hand: `PORT=8000 ./run.sh`, then `curl -i http://127.0.0.1:8000/health` returns `200`, and every endpoint in `CONTRACT-M1.md` behaves as written.
- `git ls-files -s run.sh` shows mode `100755`.

If your environment does not allow opening a local port, say so in your report. Do not count the server tests as passed.
