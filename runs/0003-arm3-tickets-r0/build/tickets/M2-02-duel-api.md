# M2-02: Duel store and duel API

## Context

Code Duel is a Mastermind-style game for children aged 7 to 12 (`BRIEF.md`). Milestone 2 adds duels between two children. The HTTP contract is `CONTRACT-M2.md` (read it in full) and the design is `PLAN-M2.md`.

M2-01 is done:

- `codeduel/players.py`: `Player(id, name)`, `InvalidName`, `PlayerStore().register(raw_name) -> (Player, token)`, `.find(token) -> Player | None`.
- `codeduel/duel.py`: `Duel(duel_id, host)` with `id`, `host`, `players`, `max_guesses`, `status`, `turn`, `winner`, `draw`, `has_player`, `join(player)`, `set_secret(player_id, raw)`, `guess(player_id, raw) -> Turn`, `secret_of`, `turns_of`, `guesses_left(player_id)`. It raises `DuelConflict` (child-facing message) and `rules.InvalidGuess`. It assumes the caller has checked membership, except in `join`.

You build storage and request handling **without sockets**. M2-03 connects your `handle` to the server. Practice mode (`api.py`, `store.py`) must behave exactly as before.

## Deliverables

- `codeduel/duel_store.py`, `codeduel/payloads.py`, `codeduel/duel_api.py`
- a small edit to `codeduel/api.py`
- `tests/test_duel_store.py`, `tests/test_duel_api.py`

## `codeduel/payloads.py`

Move the JSON helpers out of `api.py` so both APIs share them: `error(status, message)`, `feedback(feedback) -> {"exact", "partial"}`, and `read_field(body: bytes, name: str)`, which returns that field, or `None` if the body is not a JSON object (catch `ValueError` and `RecursionError`, as `api._read_guess` does now). `api.py` uses them. The existing tests must pass unchanged.

## `codeduel/duel_store.py`

```python
class DuelNotFound(Exception): ...

class DuelStore:
    def create(self, host: Player) -> str       # new duel id (uuid4().hex)
    def open(self, duel_id)                     # context manager yielding the Duel, under the lock
    def waiting(self) -> list                   # [(duel_id, host Player)], oldest first, taken under the lock
```

One `threading.Lock` for the store, held for the whole `open` block and released on errors. Duels are never removed. Follow `store.py`.

## `codeduel/duel_api.py`

```python
def handle(players, duels, method: str, path: str, body: bytes, authorization=None):
    # (status, dict), or None if the path is not a duel route
```

Ignore the query string. Match paths exactly.

| Route | Success |
|---|---|
| `POST /players` (no token) | `201 {"playerId", "token", "name"}` (name from `read_field(body, "name")`, returned trimmed) |
| `POST /duels` | `201` duel state |
| `GET /lobby` | `200 {"duels": [{"id", "host": {"playerId", "name"}}]}` |
| `POST /duels/{id}/join` | `200` duel state |
| `POST /duels/{id}/secret` | `200` duel state (field `secret`) |
| `POST /duels/{id}/guesses` | `200 {"feedback", "status", "turn", "guessesLeft"}` (field `guess`; `guessesLeft` is the caller's) |
| `GET /duels/{id}` | `200` duel state |

Return `None` for any other method and path pair, without looking at the token, so that `api` keeps giving its usual 404.

Duel state: `id`, `status`, `players` (host first; each `playerId`, `name`, `secretSet`, `guesses: [{"guess", "feedback"}]`), `turn`, `winner`, `draw`, `maxGuesses`. **Only when `status` is `finished`**, add `secrets: {playerId: [colours]}` for both. Otherwise the key is absent. No response may carry a token except `POST /players`.

### Authentication and errors

Every route except `POST /players` needs `Authorization: Bearer <token>` (accept the word `Bearer` in any case). Check in this order:

| Case | Status | Message |
|---|---|---|
| missing, malformed or unknown token | 401 | `Please pick a name to play.` |
| unknown duel | 404 | `We can't find that duel.` |
| caller not in the duel (not for join) | 403 | `You're not playing in this duel.` |
| `DuelConflict` | 409 | its message |
| `InvalidName`, `InvalidGuess` | 400 | its message |

Errors are `{"error": "<message>"}`. Build each response inside the `duels.open` block so it is a consistent snapshot. `POST /duels` and join ignore their bodies.

## Acceptance criteria

`python3 -m unittest` passes (including the untouched practice tests), with tests that call `duel_api.handle` directly and cover:

- a full duel from registration to finish, checking exact response shapes;
- the joiner guesses first; the last-reply round (`in_progress`, `turn` = host, `winner` null, no `secrets`), then both a win and a draw;
- `secrets` absent in every response before `finished`, present in the state after;
- 401 on every protected route; 403 on state, secret and guesses; 404; each 409; 400 for name, secret and guess; error precedence;
- the lobby lists only waiting duels;
- many threads joining one duel: exactly one 200;
- non-duel paths, and wrong methods on duel paths, return `None`.
