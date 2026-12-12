# M2-03: duel store, duel endpoints and end-to-end tests

## Context

Code Duel is a Mastermind-style game for children. Two children, each on their own device, set
secret codes and take turns guessing the other's. The app is checked from outside, over HTTP,
against `CONTRACT-M2.md` (and `CONTRACT-M1.md`, which must keep working). See also `PLAN-M2.md`.
Python 3.9 or later, **standard library only**.

This ticket needs M2-01 and M2-02, which provide:

- `codeduel/players.py`: `Player(id, name)`.
- `codeduel/duel.py`: `WAITING`, `SETUP`, `IN_PROGRESS`, `FINISHED`, `NotAllowed`, and
  `Duel(duel_id, host)` with `id`, `max_guesses`, `seats` (host first; each has `player`, `secret`,
  `history` of `(guess, Feedback)`), `status`, `turn`, `winner`, `draw`, `seat(player_id)`,
  `guesses_left(player_id)`, `can_join`/`join(player)`, `can_set_secret`/`set_secret(player_id, code)`,
  `can_guess`/`add_guess(player_id, guess) -> Feedback`. All turn and result rules live here.
- `codeduel/api.py`: `Api(store, players=None).handle(method, path, body, authorization=None)`,
  with token authentication (401) for routes marked as needing a player, whose actions are called
  as `action(player, body, *groups)`.
- `codeduel/replies.py`: `error(status, message)`, `read_object(body)` (dict or `None`).
- `codeduel/rules.py`: `parse_guess(raw) -> tuple`, `InvalidGuess` (child-facing message).

## Deliverables

### `codeduel/store.py`: add `DuelStore`

```python
class DuelStore:
    def create(self, host)      # context manager: stores a new Duel and yields it, lock held
    def open(self, duel_id)     # context manager: yields Duel or None, lock held
    def waiting(self)           # [(duel_id, host Player)] for waiting duels, oldest first
```

One `threading.Lock`, held for the whole `with` block, so checking, changing and building the
response are one step. `create` must hold it too: the duel appears in the lobby as soon as it is
stored, and the 201 reply must still say `waiting`. The lock is not re-entrant, so do not call the
store inside a block. Duel id: `uuid.uuid4().hex`.

### `codeduel/duel_api.py`

`DuelApi(duels)` holds the duel handlers and response shapes and exposes its routes.
`Api.__init__` gains `duels=None` (default: a new `DuelStore()`) and registers them, all needing a
player. `__main__.py` passes a `DuelStore()`.

| Request | Success |
|---|---|
| `POST /duels` | 201 duel state |
| `GET /lobby` | 200 `{"duels": [{"id", "host": {"playerId", "name"}}]}` |
| `POST /duels/{id}/join` | 200 duel state |
| `POST /duels/{id}/secret`, body `{"secret": [...]}` | 200 duel state |
| `POST /duels/{id}/guesses`, body `{"guess": [...]}` | 200 guess reply |
| `GET /duels/{id}` | 200 duel state |

`POST /duels` and join ignore their bodies. Extra body keys are ignored. The lobby includes the
caller's own waiting duels. One child may be in any number of duels.

Duel state, with exactly these keys:

```json
{"id": "...", "status": "in_progress",
 "players": [{"playerId": "...", "name": "...", "secretSet": true,
              "guesses": [{"guess": ["red","blue","green","yellow"], "feedback": {"exact": 1, "partial": 2}}]}],
 "turn": "<playerId or null>", "winner": null, "draw": false, "maxGuesses": 8}
```

The host is first in `players`. Only when `status` is `finished`, add
`"secrets": {"<playerId>": [...], "<playerId>": [...]}`.

Guess reply, with exactly these keys (never `secrets`, even on the last guess):

```json
{"feedback": {"exact": 1, "partial": 2}, "status": "in_progress", "turn": "<playerId or null>",
 "guessesLeft": 7}
```

`guessesLeft` is the caller's own.

### Secrecy

No response may contain a `secret` or `secrets` field before the duel is finished, **not even the
caller's own secret**. Build secrets into a response in one function only. If the joiner cracks the
code, the host still has a turn and the state shows that winning guess, which equals the host's
secret. This is intended (see `PLAN-M2.md`): do not hide or alter guesses.

### Errors, all `{"error": "<message>"}`

Check in this order: token (401, already done by `Api`), duel exists (404), caller is a player
(403, not for join), state allows it (409), body (400). A rejected request changes nothing.

| Status | Case | Message |
|---|---|---|
| 404 | unknown duel | `We can't find that duel.` |
| 403 | caller not in the duel (GET, secret, guesses) | `You are not playing in this duel.` |
| 409 | host joins own duel | `You can't join your own duel.` |
| 409 | join when not waiting | `This duel can't be joined any more.` |
| 409 | secret while waiting | `Wait for another player to join first.` |
| 409 | secret already set (any later status) | `Your secret code is already locked in.` |
| 409 | guess while waiting or in setup | `The duel hasn't started yet.` |
| 409 | guess after the finish | `This duel is over.` |
| 409 | guess out of turn | `It's not your turn yet.` |
| 400 | secret body not a JSON object | `We couldn't read your secret code. Please try again.` |
| 400 | guess body not a JSON object | `We couldn't read your guess. Please try again.` |
| 400 | invalid or missing code | the `InvalidGuess` message (pass `None` if the key is missing) |

### `README.md`

Describe duels briefly, point to `CONTRACT-M2.md`, and say that players and duels are lost on
restart. Devices on the same network use the server machine's address and `PORT`.

## Tests and acceptance

`tests/test_duel_api.py` (in process) and additions over a real port in `tests/test_server.py`.
`python3 -m unittest discover` passes, with the milestone 1 tests unmodified, covering:

- a full duel: create, lobby, join (leaves the lobby), both secrets, guesses, finish with `secrets`
- the joiner has the first turn; the joiner-cracks-first case gives the host one more guess; a draw
- after every request before the finish, no response has a `secret`/`secrets` key
- the exact set of response keys for each endpoint
- every row of the error table, plus 401 on each duel endpoint, and the order (for example a
  stranger sending a bad body gets 403, a wrong-turn bad body gets 409)
- two duels at once do not affect each other
- many threads joining one duel: exactly one gets 200; many threads guessing on one turn: exactly
  one gets 200

Finally, run `PORT=8765 ./run.sh` and play a duel with `curl`.
