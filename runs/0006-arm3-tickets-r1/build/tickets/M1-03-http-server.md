# M1-03: HTTP server and run script

Last of three tickets. Needs M1-01 and M1-02 to be in the repository.

## Context

Code Duel is a Mastermind-style game for children. The app is checked from outside, over HTTP, against `CONTRACT-M1.md`. `BRIEF.md` requires that `./run.sh` in the repository root starts the server on the port in the `PORT` environment variable. The design is in `PLAN-M1.md`. Python 3.9 or later, standard library only.

The behaviour is already written: `codeduel.api.handle(registry, method, path, body)` returns `(status, dict)`, and `codeduel.registry.GameRegistry(secret_factory=...)` holds the games. This ticket only connects them to HTTP.

## Build

### `codeduel/server.py`

- `make_server(port, registry, host="0.0.0.0")` returns a `ThreadingHTTPServer` that has not started serving. Port 0 picks a free port, for tests.
- One registry is shared by all requests.
- Set `request_queue_size = 128` on the server class and `timeout = 10` on the handler, so bursts are not refused and silent clients do not hold threads. Keep the default HTTP/1.0.
- `GET` and `POST` read the body by `Content-Length` (missing means empty) and call `handle`, passing `self.path`.
- A `Content-Length` that is not a whole number from 0 to 10000 gets 400 without reading the body.
- Every response is JSON, with `Content-Type: application/json` and a correct `Content-Length`. This includes the standard library's own errors, such as for `PUT`: override `send_error` to send `{"error": ...}` with the same status.
- An unexpected exception from `handle` is logged and answered with 500 `{"error": ...}`.
- `main()` reads `PORT`, exits with a clear message if it is missing or not a number, then serves until interrupted. Ctrl-C exits without a traceback.
- End with `if __name__ == "__main__": main()`.

### `run.sh`

Executable (`chmod +x`, and committed with that mode). It must work when called from any directory:

```sh
#!/bin/sh
cd "$(dirname "$0")" && exec python3 -m codeduel.server
```

### `README.md`

How to run (`PORT=8000 ./run.sh`), how to test (`python3 -m unittest`), and one `curl` example.

## Tests

`tests/test_server.py`: start `make_server(0, registry, host="127.0.0.1")` in a thread and use `http.client` or `urllib`. Shut the server down and close it afterwards. Cover:

- each route in the contract, with its status and `Content-Type`;
- a game played to a win with a fixed secret;
- an empty body and `{}` on `POST /games`;
- JSON errors for an unknown path, `PUT`, and an oversized `Content-Length`.

## Done when

- `python3 -m unittest` passes.
- With `PORT=<free port> ./run.sh` running, `curl` can check health, start a game, make a guess and read the game back, as `CONTRACT-M1.md` describes.
