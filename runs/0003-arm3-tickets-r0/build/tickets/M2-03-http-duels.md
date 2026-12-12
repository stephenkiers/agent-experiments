# M2-03: Serve duels over HTTP

## Context

Code Duel is a Mastermind-style game for children aged 7 to 12 (`BRIEF.md`). The app is checked from outside, over HTTP, against `CONTRACT-M1.md` (practice) and `CONTRACT-M2.md` (duels). The design is `PLAN-M2.md`.

M2-01 and M2-02 are done. All duel behaviour already works through:

- `codeduel.duel_api.handle(players, duels, method, path, body, authorization) -> (status, dict) | None` (`None` means "not a duel route")
- `codeduel.players.PlayerStore()`, `codeduel.duel_store.DuelStore()`

You connect it to `codeduel/server.py`. The server must contain no game logic.

Constraints: Python 3.9 or later, standard library only.

## Deliverables

- edits to `codeduel/server.py`
- duel tests in `tests/test_server.py` (or a new test file)
- `README.md`: mention duels and `CONTRACT-M2.md`, with a short `curl` example using the `Authorization` header

`__main__.py` and `run.sh` should need no change.

## Changes to `server.py`

- Each server holds one `PlayerStore` and one `DuelStore`, shared by all requests, next to the existing `GameStore`. Keep the current arguments of `make_server` working.
- In `_handle`, after reading the body, call `duel_api.handle(..., self.headers.get("Authorization"))`. If it returns `None`, call `api.handle(store, method, path, body)` as now. Both calls stay inside the existing `try`, so an unexpected error still gives a JSON 500.
- Keep all existing transport behaviour (body limits, JSON errors, timeouts). Never log tokens or headers.

## Acceptance criteria

- `python3 -m unittest` passes, with the existing tests unchanged.
- Over real HTTP (see `ServerTest` in `tests/test_server.py` for the setup):
  - register two players; host opens a duel; it appears in the other's lobby; join; both set secrets; the joiner guesses first; play to a finish;
  - no response before the finish has a `secrets` key; the final state has both;
  - 401 without a header, 403 for a third player, 404, 409 and 400 arrive with JSON error bodies;
  - a name with accents and emoji comes back unchanged;
  - two duels running at once do not affect each other;
  - practice mode works on the same server with no `Authorization` header.
- By hand: `PORT=8000 ./run.sh`, then walk through every endpoint of both contracts with `curl`.

If your environment does not allow opening a local port, say so in your report. Do not count the server tests as passed.
