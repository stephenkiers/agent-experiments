# Milestone 2 plan: duels

Sources: `BRIEF.md`, `M2.md`, `CONTRACT-M2.md`, `CONTRACT-M1.md`, `ANSWERS.md` (answers to the questions in `QUESTIONS.md`).

## 1. Behaviour

### From the product owner
| Topic | Rule |
|---|---|
| Guess limit | 8 each |
| Who guesses first | The player who joined, not the host |
| Cracking the code | The duel is decided at the end of a round (joiner's guess, then host's). If the joiner cracks it, the host still guesses once; both cracking it is a draw, otherwise the joiner wins. If only the host cracks it, the host wins at once |
| Nobody cracks it | Draw once both have used 8 guesses |
| Secrets | Locked once set |

### Decided by us (left to our call)
| Topic | Rule |
|---|---|
| Host setting a secret while waiting | Not allowed (409) |
| Several unfinished duels per player | Allowed, no limit |
| A child who stops playing | Nothing expires. Duels and identities last until the server restarts |
| Same name twice | Allowed; players are told apart by `playerId` |
| Spaces around a name | Removed, then 1 to 20 characters. The trimmed name is stored and returned |
| Rude names | Not filtered in this milestone |

Secrets and duel guesses follow the practice rules: 4 pegs, 6 colours, repeats allowed, any letter case in, lower case out. An invalid one is rejected and uses no turn.

## 2. Design

As in milestone 1, game logic knows nothing about HTTP, and HTTP code knows nothing about scoring.

```
codeduel/
  rules.py      changed: parse_guess takes a label, so errors can say "A secret code"
  game.py       unchanged
  player.py     new: Player and name validation
  duel.py       new: one duel: state, lock, turns, winner
  store.py      changed: adds PlayerStore, DuelStore and a Stores bundle
  http_json.py  new: BadRequest, parse_object, error, feedback_view (moved from api.py)
  api.py        changed: routing, error mapping, practice handlers
  duel_api.py   new: player, lobby and duel handlers, and their JSON shapes
  server.py     changed: passes the Authorization header to the API
  __main__.py   changed: builds Stores
tests/
  test_duel.py  test_duel_api.py  (new)
```

Dependencies point one way: `__main__` → `server` → `api` → `duel_api` → `store` → `game` / `duel` / `player` → `rules`. Both API modules use `http_json`; `duel_api` never imports `api`. `duel` reuses the `Turn` dataclass from `game`.

### How a request flows
`server` reads the body and the `Authorization` header → `api.handle(stores, method, path, body, authorization=None)` matches the route → for duel routes, `duel_api` identifies the player through `stores.players`, finds the duel in `stores.duels` and calls it → the `Duel` checks, changes and returns a snapshot under its lock → `duel_api` turns the snapshot into JSON.

`Stores(games, players, duels)` replaces the single `GameStore` argument of `handle` and `Server`. Practice handlers use `stores.games`.

### `player.py`
- `Player(id, name)`: frozen. It has no token, so a view cannot leak one.
- `parse_name(value) -> str`: requires a string, strips it, requires 1 to 20 characters. Raises `InvalidName`.

### `duel.py`
`Duel(duel_id, host)` holds the joiner, both secrets, both guess lists, `turn`, `winner`, `draw`, `status` and one lock.

| Method | Allowed when | Effect | Otherwise |
|---|---|---|---|
| `join(player)` | `waiting`, not the host | `setup` | `DuelConflict` |
| `set_secret(player_id, raw)` | `setup`, caller has no secret yet | stores it; with both set, `in_progress` and `turn` = joiner | `DuelConflict`, then `InvalidGuess` |
| `make_guess(player_id, raw)` | `in_progress`, caller's turn | scores against the other secret, then applies the turn rule | `DuelConflict`, then `InvalidGuess` |
| `check_player(player_id)` | caller is host or joiner | nothing | `NotAPlayer` |
| `state()` | always | returns a frozen `DuelState` | |

`set_secret` and `make_guess` call `check_player` themselves. Every check and change happens under the lock, so two joiners cannot both get in, a secret cannot be set twice, and a player cannot take two turns.

Turn rule, after recording a guess:
- **Joiner guessed:** `turn` = host, whatever the result.
- **Host guessed** (round over): both have cracked → draw; one has cracked → that player wins; neither and 8 guesses used → draw; otherwise `turn` = joiner.

Finishing sets `status = finished` and `turn = None`. A winner and `draw = true` never occur together.

### `store.py`
- `PlayerStore.register(name) -> (Player, token)` and `by_token(token) -> Player` (raises `Unauthorized`). The id is `uuid4().hex`; the token is `secrets.token_urlsafe(32)` and is separate from the id, which everyone can see.
- `DuelStore.create(host)`, `get(id)` (raises `UnknownDuel`) and `waiting()`, which returns snapshots of waiting duels, oldest first.
- Each store has its own lock. `waiting()` copies the list of duels, releases the store lock, then reads each duel, so no two locks are ever held together.

### API
| Request | Success | Body |
|---|---|---|
| `POST /players` | 201 | `playerId`, `token`, `name` |
| `POST /duels` | 201 | duel state |
| `GET /lobby` | 200 | `duels`: `id` and `host` (`playerId`, `name`) |
| `POST /duels/{id}/join` | 200 | duel state |
| `POST /duels/{id}/secret` | 200 | duel state |
| `POST /duels/{id}/guesses` | 200 | `feedback`, `status`, `turn`, `guessesLeft` (the caller's) |
| `GET /duels/{id}` | 200 | duel state |

The duel state is built by one function, with exactly the contract's fields. `players` is host first (only the host while waiting), even though the joiner guesses first. The same function is the only place that adds `secrets`, and only when `status` is `finished`. There is no "your own secret" field, even for its owner.

Errors are `{"error": "<message>"}`, in plain English a child can read. Checks run in this order, and the first failure answers:

| Order | Check | Code |
|---|---|---|
| 1 | Unknown path; known path with the wrong method | 404; 405 |
| 2 | Token missing, malformed or unknown (every route except `POST /players`) | 401 |
| 3 | Unknown duel | 404 |
| 4 | Caller is not a player (not checked for join) | 403 |
| 5 | Body is not a JSON object | 400 |
| 6 | Wrong status, wrong turn, secret already set, host joining | 409 |
| 7 | Invalid name, secret or guess | 400 |

- The header is `Bearer <token>`; the word `Bearer` is accepted in any case.
- `POST /duels` and join accept an empty body or a JSON object and ignore its fields, like `POST /games`.

### Privacy of secrets
When the joiner cracks the code, the host still has one guess, so the duel is not finished. The joiner's winning guess is in the guess list and matches the host's secret, as the contract requires guesses to be shown. Only the two players can read it: the joiner who worked it out and the host who chose it. No `secrets` field is sent until the host has replied.

Request logs contain the method and path, not headers, so tokens are not logged.

## 3. Steps, in order

Each step ends with `python3 -m unittest` passing.

1. **Prepare without changing behaviour.** Add `http_json.py`, the `Stores` bundle (games only at first) and the new `handle` and `Server` argument. In `test_api.py` and `test_server.py` change only the setup lines; every assertion stays as it is, which shows practice mode is unchanged.
2. **Rules and players.** Add the label to `parse_guess` (practice messages stay the same). Write `player.py`, with tests for trimming, 0, 1, 20 and 21 characters, only spaces and non-strings.
3. **Duel logic.** Write `duel.py` and `test_duel.py`: each status change and each refused action; joiner first; joiner cracks and host misses (joiner wins); both crack (draw); only host cracks (host wins); both crack on guess 8 (draw); nobody cracks (draw after 16 guesses); invalid input keeping the turn; concurrent joins (one succeeds) and concurrent guesses (one is recorded).
4. **Stores.** Add `PlayerStore` and `DuelStore`, and complete `Stores`.
5. **Duel API.** Write `duel_api.py`, the routes and `test_duel_api.py`: every endpoint, every row of the check order, the lobby listing only waiting duels, and two duels running side by side. One test plays whole duels and checks that no response before `finished` has a `secrets` field or anyone's token (apart from the `POST /players` reply).
6. **Server.** Pass the header through. Extend `test_server.py` with a full duel over HTTP between two tokens, and a 401.
7. **Contract check and README.** Run `PORT=<free port> ./run.sh`, walk through both contract files with real requests, and describe duels in `README.md`.

Steps 6 and 7 need permission to listen on a local port. If the build environment blocks that, report those checks as not run.

## 4. Not in this milestone
Accounts and passwords, saved state, leaving or forfeiting a duel, expiry, turn time limits, name filtering and a browser page.
