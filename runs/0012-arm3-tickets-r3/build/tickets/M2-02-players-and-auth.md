# M2-02: players and authentication

## Context

Code Duel is a Mastermind-style game for children. Milestone 2 adds two-player duels. A child first
picks a name and gets an identity for the session; there are no accounts or passwords. See
`CONTRACT-M2.md` and `PLAN-M2.md`. Python 3.9 or later, **standard library only**.

This ticket needs M2-01, which provides `codeduel/players.py`: `Player(id, name)`,
`InvalidName` (its message is shown to children) and `parse_name(raw) -> str` (validates and
trims).

This ticket adds `POST /players` and the token check that the duel endpoints (M2-03) will use.
Practice mode must keep working exactly as before: **do not modify the existing tests' expectations.**

## Deliverables

### `codeduel/store.py`: add `PlayerStore`

```python
class PlayerStore:
    def create(self, name) -> tuple      # (Player, token)
    def find(self, token)                # Player or None
```

In memory, safe to use from many threads (its own `threading.Lock`). Player id: `uuid.uuid4().hex`.
Token: `secrets.token_urlsafe(32)`. The two must be different values: the id is public, the token
is not. Duplicate names are allowed and give different players.

### `codeduel/replies.py` (new)

Move the `_error` and `_read_object` helpers out of `api.py` into this module (without the leading
underscore: `error(status, message)`, `read_object(body)`), so M2-03 can share them.

### `codeduel/api.py`

```python
class Api:
    def __init__(self, store, players=None)      # default: a new PlayerStore()
    def handle(self, method, path, body, authorization=None)
```

`authorization` is the raw `Authorization` header value or `None`. The defaults keep existing
callers working.

Add the route `POST /players` (no token needed). Body `{"name": "..."}`, extra keys ignored.

- `201 {"playerId": "...", "token": "...", "name": "<trimmed name>"}`, exactly these keys.
- `400 {"error": "Pick a name with 1 to 20 characters."}` for an invalid or missing name, and for a
  body that is not a JSON object.

Add authentication for routes that need it:

- A method such as `_authenticate(authorization)` returns the `Player`, or `None`. Accept
  `Bearer <token>`, with the word `Bearer` in any case. Anything else (missing, other scheme, no
  token, unknown token) is not authenticated.
- The reply is `401 {"error": "We don't know who you are. Pick a name first."}`.
- Route entries need a way to say "needs a player"; such an action is called as
  `action(player, body, *groups)`. Routes without it keep `action(body, *groups)`.
- Order: unknown path (404) and wrong method (405) first, then authentication. So
  `GET /players` is 405.

No route needs a player yet. M2-03 adds them. Test the mechanism by adding a route to an `Api`
instance in the test.

`/health` and `/games...` need no token and ignore any `Authorization` header.

### `codeduel/server.py`

Pass `self.headers.get("Authorization")` as the fourth argument to `api.handle`. Change nothing
else. Never log tokens.

### `codeduel/__main__.py`

Pass a `PlayerStore()` to `Api`.

## Tests and acceptance

`python3 -m unittest discover` passes, covering:

- `PlayerStore`: create then find, unknown token, two players with one name
- `POST /players`: success with trimmed name, each 400 case, `GET /players` is 405
- authentication: valid token, lower-case `bearer`, and each rejected form
- one test over a real socket (see `tests/test_server.py`) showing the header reaches the API
- practice endpoints work with and without an `Authorization` header

`PORT=8765 ./run.sh` then `curl -d '{"name":"Ana"}' localhost:8765/players` returns 201.
