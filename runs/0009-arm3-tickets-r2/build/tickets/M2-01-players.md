# M2-01: players, tokens and network access

## Context

Code Duel is a Mastermind-style code-breaking game for children (see `BRIEF.md`). Milestone 1
(single-player practice mode) is built. Milestone 2 adds duels between two children on their own
devices on the same network (`M2.md`, `CONTRACT-M2.md`, `PLAN-M2.md`). This ticket is the first of
three: player identities and the plumbing the duel endpoints need. No duels yet.

Python 3.9 or later, standard library only.

Existing code: `codeduel/server.py` (`create_server(port, store)`, binds `127.0.0.1`) calls
`codeduel/api.py` `handle(store, method, path, body) -> (status, dict)`, where `store` is a
`store.GameStore`.

**Practice mode must keep behaving exactly as before**, including its error messages and needing no
token.

## Build

### `codeduel/players.py`

```python
MAX_NAME_LENGTH = 20

class InvalidName(ValueError): ...      # str(error) is a message fit to return to a client

@dataclass(frozen=True)
class Player:
    id: str                             # public, uuid.uuid4().hex
    name: str

def parse_name(value) -> str: ...

class PlayerStore:                      # thread-safe, in memory
    def register(self, name) -> tuple:  # (Player, token); name already parsed
    def by_token(self, token) -> Optional[Player]:
```

The token is `secrets.token_urlsafe(32)`, never equal to or derived from the player id. Two players
may have the same name; each gets their own id and token.

`parse_name`, in this order:

1. Not a string: invalid.
2. `value.strip()`.
3. Invalid if empty or longer than 20 characters (`len`).
4. Invalid if any character has `unicodedata.category` `Cc`, `Cs`, `Zl` or `Zp`.
5. Invalid if no character is visible, that is, every category starts with `C` or `Z` (for
   example a name made only of zero-width spaces).

Return the stripped name. Emoji (including joined ones, which contain `U+200D`), symbols and any
language are allowed. There is no word filter.

### `codeduel/app.py`

```python
@dataclass
class App:
    games: GameStore = field(default_factory=GameStore)
    players: PlayerStore = field(default_factory=PlayerStore)
```

### `codeduel/apiutil.py`

Move the shared helpers out of `api.py` so that the duel routes (ticket M2-03) can use them without
a circular import.

- `error(status, message) -> (status, {"error": message})`
- `feedback(value) -> {"exact": ..., "partial": ...}`
- `turns(items) -> [{"guess": [...], "feedback": {...}}, ...]` from `game.Turn` items
- `class BadRequest(ValueError)` and `read_field(body: bytes, key: str)`: decode UTF-8 JSON and
  return `data[key]`. Raise `BadRequest("body must be JSON")` (catch `ValueError` and
  `RecursionError`) or `BadRequest(f"body must be an object with a {key}")`.
- `authenticate(players, authorization) -> Optional[Player]`: `authorization` is the header value
  or `None`. Accept `Bearer <token>`, scheme in any letter case. Anything else, or an unknown
  token, gives `None`.

### `codeduel/api.py`

`handle(app, method, path, body, authorization=None)`. Practice routes use `app.games`.

New route, no token needed: `POST /players` with `{"name": ...}` answers
`201 {"playerId": ..., "token": ..., "name": <stripped name>}`. A bad body or name is `400`. Put it
in a new `codeduel/duel_api.py` with a function
`handle(app, method, parts, body, authorization)` that returns `(status, dict)`, or `None` if the
route is not its own, so that `api.handle` can end with `404 {"error": "not found"}`. `parts` is
the path split on `/` with the query string removed, as `api.py` already does.

### `codeduel/server.py` and `codeduel/__main__.py`

- `create_server(port, app, host="127.0.0.1")`.
- The handler passes `self.headers.get("Authorization")` to `api.handle`.
- `__main__` builds one `App()` and passes `host="0.0.0.0"`, so that other devices on the network
  can connect.

## Tests

- Update the setup and calls in `tests/test_api.py` and `tests/test_server.py` for the new
  signatures. Do not change what they assert.
- `tests/test_players.py`: each `parse_name` rule, including 20 and 21 characters, a 20-character
  name with surrounding spaces, `"   "`, a newline inside a name, zero-width spaces only, an emoji
  name and a non-Latin name; distinct ids and tokens for equal names; `by_token` for known and
  unknown tokens.
- `authenticate`: valid, `None`, empty, no scheme, `Basic`, `Bearer` with no token, unknown token.
- `POST /players`: `201` shape; `400` for missing, empty, non-string and non-JSON.

`tests/test_server.py` opens a local port. In a sandbox that forbids that it fails with
`PermissionError`; run it where binding is allowed.

## Done when

- `python3 -m unittest discover -s tests -t .` passes.
- `PORT=8000 ./run.sh` starts, `POST /players` works with `curl`, and the server is listening on
  all interfaces.
