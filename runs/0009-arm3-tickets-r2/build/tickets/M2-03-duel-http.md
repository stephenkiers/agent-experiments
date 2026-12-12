# M2-03: lobby and duel endpoints

## Context

Code Duel is a Mastermind-style code-breaking game for children (see `BRIEF.md`). This ticket is
the last of three for milestone 2 (`PLAN-M2.md`): serve duels as described in `CONTRACT-M2.md`.
Read that file; the app is checked from outside, over HTTP, against it.

Python 3.9 or later, standard library only.

Already in the repository:

- `codeduel/api.py`: `handle(app, method, path, body, authorization=None)`, which passes
  non-practice routes to `codeduel/duel_api.py`
  `handle(app, method, parts, body, authorization)` (returns `None` for a route that is not its
  own). `duel_api` already serves `POST /players`.
- `codeduel/app.py`: `App(games, players)`.
- `codeduel/apiutil.py`: `error`, `feedback`, `turns`, `BadRequest`, `read_field(body, key)`,
  `authenticate(players, authorization)` returning a `Player(id, name)` or `None`.
- `codeduel/duel.py`: `Duel` with `has_player(id)`, `join(player)`, `set_secret(id, code)`,
  `guess(id, colours)`, `snapshot()`; the actions return a `DuelSnapshot` or raise `DuelConflict`.
  Snapshot fields: `id`, `status`, `players` (host first; each with `id`, `name`, `secret_set`,
  `turns`, `secret`, which is `None` until finished), `turn`, `winner`, `draw`, `max_guesses`, and
  `guesses_left(player_id)`. The duel logic (who goes first, when it ends) is complete there.
- `codeduel/duel_store.py`: `DuelStore` with `create(host)`, `get(id)`, `waiting()`.
- `codeduel/rules.py`: `parse_guess(value)` returns a tuple or raises `InvalidGuess`.

## Build

Add `duels: DuelStore` (default factory) to `App`, and these routes to `duel_api.py`:

| Request | Success |
| --- | --- |
| `POST /duels` (body ignored) | `201` duel state |
| `GET /lobby` | `200 {"duels": [{"id", "host": {"playerId", "name"}}]}` |
| `GET /duels/{id}` | `200` duel state |
| `POST /duels/{id}/join` (body ignored) | `200` duel state |
| `POST /duels/{id}/secret`, `{"secret": [...]}` | `200` duel state |
| `POST /duels/{id}/guesses`, `{"guess": [...]}` | `200` guess result |

The lobby lists every waiting duel, including the caller's own. Ids are one non-empty path segment.
Query strings are ignored.

Duel state (`secretSet`, `guesses` and so on come from the snapshot):

```json
{"id": "...", "status": "waiting",
 "players": [{"playerId": "...", "name": "...", "secretSet": false, "guesses": []}],
 "turn": null, "winner": null, "draw": false, "maxGuesses": 8}
```

Only when the status is `finished`, add `"secrets": {"<playerId>": [...], "<playerId>": [...]}`.
Otherwise omit the key. No response may reveal a secret before then; do not echo the submitted
secret in any response or error.

Guess result, for the guess just made; `guessesLeft` is the caller's:

```json
{"feedback": {"exact": 1, "partial": 2}, "status": "in_progress", "turn": "...", "guessesLeft": 7}
```

It has no `secrets` key even when the guess finishes the duel; the contract puts secrets in the
duel state.

### Errors

`{"error": "<short plain English>"}`. Check in this order:

1. Missing or unknown token: `401`. This comes before looking up the duel.
2. Unknown duel: `404`.
3. Caller not one of the duel's players: `403` (`GET`, `secret`, `guesses`; not `join`).
4. `400`: body not JSON, key missing, or code not valid.
5. `DuelConflict`: `409`, with its message.

So a third player joining a full duel gets `409`, and the same player reading it gets `403`.
An unknown path or method is `404 {"error": "not found"}` with or without a token.

A secret is validated exactly like a guess. Change `parse_guess` to
`parse_guess(value, noun="guess")` and use `noun` in its "must be a list" message, so that a bad
secret is not reported as a bad guess. Practice mode's messages must not change.

No change to `server.py` should be needed.

## Tests

`tests/test_duel_api.py`, calling `api.handle` with `App()`:

- A whole duel: register two players, open, see it in the lobby, join (leaves the lobby), set both
  secrets, guess in turn (joiner first) to a win; check exact keys and values at each step.
- A draw, and `secrets` present only in the finished state, keyed by player id. While unfinished,
  no response has a `secrets` key.
- `401` on each duel endpoint with no token and a bad token, including for an unknown duel id.
- `404`, `403` for a third player, each `409` (join own duel, join a full duel, secret while
  waiting, secret twice, guess in setup, out of turn, after finish), and `400` for bad secrets and
  guesses, which change nothing.
- Two duels at once do not affect each other.

`tests/test_server.py`: add one test that registers two players over HTTP with the `Authorization`
header and plays a duel to the end. That file opens a local port and fails with `PermissionError`
in a sandbox that forbids it; run it where binding is allowed.

## Done when

- `python3 -m unittest discover -s tests -t .` passes, with the practice tests' assertions
  unchanged.
- `PORT=8000 ./run.sh` starts the server and two players can play a duel with `curl` as in
  `CONTRACT-M2.md`.
