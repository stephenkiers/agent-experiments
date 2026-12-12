# M2-03: duel routes over HTTP

Last of three tickets for milestone 2. Needs M2-01 and M2-02 to be in the repository.

## Context

Code Duel is a Mastermind-style game for children (`BRIEF.md`). The app is checked from outside, over HTTP, against `CONTRACT-M2.md`, and everything in `CONTRACT-M1.md` must keep working exactly as before. The design is in `PLAN-M2.md`. Python 3.9 or later, standard library only.

The behaviour is already written. This ticket turns requests into calls on it:

- `codeduel.players.PlayerRegistry`: `create(name) -> (Player(id, name), token)` raising `InvalidName`; `authenticate(token) -> Player | None`.
- `codeduel.duel_registry.DuelRegistry`: `create(player)`, `lobby() -> [(duel_id, host)]`, `join(id, player)`, `get(id, player)`, `set_secret(id, player, value)`, `guess(id, player, value) -> (Feedback, DuelState)`. The others return `DuelState` with `id`, `status`, `players` (host first; each has `player`, `secret_set`, `turns`, `guesses_left`), `turn`, `winner`, `draw`, `max_guesses`, `secrets` (`None` until finished).
- Errors: `duel_registry.UnknownDuel`, `duel.NotInDuel`, `duel.NotAllowed`, `game.InvalidGuess`, each with a child-friendly message as `str(e)`.

## Build

### `codeduel/api.py` (small change)

Make two things reusable without changing behaviour: rename `_feedback_payload` to `feedback_payload`, and move the body reading in `_guess` into `read_field(body: bytes, name: str)`. It returns `None` if the body is not valid UTF-8 JSON (including `RecursionError` from deep nesting), is not an object, or lacks the key.

### `codeduel/duel_api.py`

```python
def handle(players, duels, method, path, body, authorization)
    # -> (status, JSON-ready dict), or None if method and path are not a route below
```

`authorization` is the raw header value or `None`. Ignore any query string. Match paths exactly (no trailing slash).

| Route | Success | Payload |
|---|---|---|
| `POST /players` (no token needed) | 201 | `playerId`, `token`, `name` |
| `POST /duels` (body ignored) | 201 | duel state |
| `GET /lobby` | 200 | `{"duels": [{"id", "host": {"playerId", "name"}}]}` |
| `POST /duels/{id}/join` (body ignored) | 200 | duel state |
| `GET /duels/{id}` | 200 | duel state |
| `POST /duels/{id}/secret`, body `{"secret": [...]}` | 200 | duel state |
| `POST /duels/{id}/guesses`, body `{"guess": [...]}` | 200 | `feedback` (`exact`, `partial`), `status`, `turn`, `guessesLeft` (the caller's own) |

Duel state:

```json
{"id": "...", "status": "waiting|setup|in_progress|finished",
 "players": [{"playerId": "...", "name": "...", "secretSet": false,
              "guesses": [{"guess": ["red","red","blue","green"], "feedback": {"exact": 1, "partial": 0}}]}],
 "turn": null, "winner": null, "draw": false, "maxGuesses": 8}
```

- `turn`, `winner` are `null` when there is none. `secrets` (`{playerId: [colours]}`) is **absent**, not `null`, until finished, then present in every duel state. The guess response never has it.
- Every route except `POST /players` needs `Authorization: Bearer <token>`. Accept the word `Bearer` in any case. A missing, malformed or unknown token is 401.
- Status codes: 401, `UnknownDuel` 404, `NotInDuel` 403, `NotAllowed` 409, `InvalidGuess` and `InvalidName` 400, in that order of precedence. Errors are `{"error": "<message>"}`.
- Pass `read_field(...)` straight to the registry, even when it is `None`, so that the error order holds. Extra keys are ignored.

### `codeduel/server.py`

- `make_server(port, registry, host="0.0.0.0", players=None, duels=None)`, creating a new `PlayerRegistry` / `DuelRegistry` when `None`. All requests share them. Existing callers must not need changes.
- In `_serve`, call `duel_api.handle(...)` with `self.headers.get("Authorization")`; if it returns `None`, call `api.handle` as now (keep that imported name, since a test patches it). Both stay inside the existing `try` that answers 500.
- Do not change body limits, `send_error` or `run.sh`. Never log the `Authorization` header.

### `README.md`

Mention duels and `CONTRACT-M2.md`, with one `curl` example of creating a player and opening a duel.

## Tests

Do not edit existing tests. Add `tests/test_duel_api.py` and `tests/test_duel_server.py` (copy the setup in `tests/test_server.py`: `make_server(0, GameRegistry(), host="127.0.0.1")` in a thread). Cover:

- each route's status and exact set of keys;
- a whole duel over real HTTP: two players, open, lobby, join, secrets, turns, finish. The joiner guesses first; if the joiner cracks the code, the host still gets one guess;
- no response before the finish holding `secrets` or either secret code (use two secrets that nobody guesses until the end);
- 401 on every protected route, including for an unknown duel;
- 404, 403, 409, 400, and their order (for example a bad body from an outsider is 403);
- two duels at once not affecting each other.

## Done when

- `python3 -m unittest` passes, existing tests unchanged.
- With `PORT=<free port> ./run.sh` running, a duel can be played with `curl` as `CONTRACT-M2.md` describes, and a practice game still works.
