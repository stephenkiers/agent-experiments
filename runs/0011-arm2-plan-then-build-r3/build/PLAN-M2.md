# Milestone 2 plan: duels

Sources: `BRIEF.md`, `M2.md`, `CONTRACT-M2.md`, `CONTRACT-M1.md`, `QUESTIONS.md`, `ANSWERS.md`, `product-answers/`.

## 1. Behaviour

### From the product owner

- The **player who joined guesses first**. Turns then alternate.
- A round is one guess by the joiner and then one by the host. If the joiner cracks the code, the host still gets their guess in that round. If the host cracks it too, it is a draw. If not, the joiner wins.
- Each player has **8 guesses**. If neither cracks the code, it is a draw.
- A secret is **locked** once set.
- From milestone 1: colours may repeat, any letter case is accepted and lower case is returned, and an invalid guess keeps the turn.

If the host cracks the code and the joiner has not, the round is already complete, so the host wins at once.

### Decisions left to us

| Topic | Decision |
|---|---|
| When a secret may be set | Only in `setup`, once per player. |
| Abandoned duels | No time limit, cancel or leave. They stay until the server restarts, including in the lobby. |
| Several duels per child | Allowed, with no limit. |
| Same name twice | Allowed. Players are told apart by id. |
| Name rules | Spaces at both ends are removed, then 1 to 20 characters. Control characters and unpaired surrogates are rejected. No word filter. |
| Caller's own duel in the lobby | Listed, like any waiting duel. Lobby order is oldest first. |

### Gaps in the contract

| Case | Decision |
|---|---|
| Order of checks on a duel endpoint | Route (404, 405), token (401), duel exists (404), caller is a player (403), duel state and turn (409), body (400). |
| Join | Token (401), duel exists (404), then 409 if not waiting or the caller is the host. Never 403. |
| `Authorization` header | `Bearer <token>`, scheme in any letter case. Anything else is 401. |
| Name not a string, too long, or body not a JSON object | 400 |
| Body of `POST /duels` and `/join` | Read and ignored. Extra fields elsewhere are ignored too. |
| `turn` outside `in_progress` | `null` |
| `winner`, `draw` before the end | `null`, `false` |
| `secrets` before the end | The key is left out. |

**Secrets and a cracked code.** While the host takes the last reply turn, the joiner's winning guess is in the duel state, and it equals the host's secret. The contract requires both players to see all guesses, and only those two can read the state: the host already knows that code and the joiner typed it. So the guess is shown as normal. The `secrets` key still appears only when the duel is finished.

## 2. Design

### Modules

```
codeduel/
  __main__.py      builds AppState and the server                 (changed)
  server.py        HTTP transport; passes Authorization on        (changed)
  api.py           routes, authentication, errors to statuses     (changed)
  practice_api.py  /health and /games handlers and their JSON     (moved out of api.py)
  duel_api.py      /players, /lobby, /duels handlers and JSON     (new)
  payloads.py      body decoding and shared JSON pieces           (new)
  state.py         AppState: games, players, duels                (new)
  store.py         in-memory tables and locking                   (changed)
  players.py       Player and name checking                       (new)
  duel.py          one duel's state and transitions               (new)
  game.py          practice game                                  (unchanged)
  rules.py         colours, limits, parsing, scoring              (small change)
```

```
__main__ -> server -> api -> practice_api, duel_api -> payloads
__main__ -> state -> store -> game, duel, players -> rules
```

Arrows point from a module to what it uses; the handlers also use the domain types and errors. Nothing imports upwards. Domain modules (`duel`, `players`, `game`, `rules`) know nothing about HTTP or JSON.

### `rules.py`

Add `parse_code(value, noun)`, which holds today's parsing and puts `noun` into the messages ("Your secret code must have 4 colours."). `parse_guess(value)` becomes `parse_code(value, "guess")`, so practice messages do not change. `InvalidGuess` keeps its name and covers both.

### `players.py`

- `Player(id, name, token)`, immutable. `id` is `uuid4().hex`. `token` is `secrets.token_urlsafe(32)`, a separate value, and is sent only in the `POST /players` response.
- `parse_name(value)` returns the trimmed name or raises `InvalidName(message)`.

### `duel.py`

`Duel(id, host, max_guesses)` stores only facts: `host`, `guest` (or `None`), `secrets` by player id, and a guess history by player id. Everything else is derived, so it cannot disagree with those facts.

| Property | Rule |
|---|---|
| `status` | `waiting` if there is no guest; else `setup` if fewer than 2 secrets; else `finished` if over; else `in_progress`. |
| over | Both have made the **same number of guesses**, and either one has cracked the code or both have used all 8. |
| `turn` | While in progress: the guest if the counts are equal, otherwise the host. Else `None`. |
| `winner` | When finished and exactly one player cracked the code: that player. Else `None`. |
| `draw` | Finished and no winner. |
| `guesses_left(player)` | `max_guesses` minus that player's guess count. |

The single "over" rule covers every ending, including the host's reply turn.

Actions:

- `join(player)`: raises `Conflict` unless waiting and `player` is not the host.
- `set_secret(player_id, raw)`: requires `setup` and no secret from this player yet; then parses and stores.
- `make_guess(player_id, raw)`: requires `in_progress` and this player's turn; parses, scores against the **other** player's secret, appends, returns the feedback.

Checks are also public (`require_player`, `check_can_set_secret`, `check_can_guess`) so the handler can report 403 and 409 before a bad body. The actions call them too, so the rules hold without the handler. A rejected action changes nothing.

Errors: `NotInDuel` (403) and `Conflict(message)` (409).

### `store.py` and `state.py`

- A small locked table (dict plus `threading.Lock`) with `add(item)` and `locked(id)`, shared by `GameStore` and `DuelStore`. `GameStore` behaves as before.
- `DuelStore.create(host)`, `locked(duel_id)` (raises `UnknownDuel`), and `waiting()`, which takes a snapshot of `(id, host)` for the lobby under the lock.
- `PlayerStore.create(name)` and `by_token(token)`.
- `AppState` holds one of each.

Each duel read or change happens inside `locked`, including building the response. So two children cannot both join one duel, one turn cannot be used twice, and no response shows a half-applied change. One lock per store is enough, as the work inside is tiny and involves no network I/O.

### API layer

`api.handle(state, method, path, body, authorization=None)` returns `(status, payload)`. It still opens no sockets.

- Each route is `(pattern, method, handler, needs_player)`. For protected routes, `api` finds the player from the header or answers 401, then passes the player to the handler. `/health`, `/games...` and `POST /players` stay open.
- Handlers raise and never build error responses. `api` maps: `Unauthorized` 401, `UnknownGame` and `UnknownDuel` 404, `NotInDuel` 403, `GameFinished` and `Conflict` 409, `InvalidGuess`, `InvalidName` and `BadBody` 400.
- `payloads.py` decodes a JSON object and takes a field from it, without raising until the handler asks, so 409 can come first. It also holds the feedback view used by both modes.

| Request | Success |
|---|---|
| `POST /players` | 201 `playerId`, `token`, `name` |
| `POST /duels` | 201 duel view |
| `GET /lobby` | 200 `duels` |
| `POST /duels/{id}/join` | 200 duel view |
| `POST /duels/{id}/secret` | 200 duel view |
| `POST /duels/{id}/guesses` | 200 `feedback`, `status`, `turn`, `guessesLeft` |
| `GET /duels/{id}` | 200 duel view |

The duel view is built in one function: `id`, `status`, `players` (host first, each with `playerId`, `name`, `secretSet`, `guesses`), `turn`, `winner`, `draw`, `maxGuesses`, and `secrets` only when finished. That function is the only place duel secrets are written to a response. Error messages never include a code.

### Server

`server.py` passes `self.headers.get("Authorization")` to `api.handle` and takes an `AppState` instead of a `GameStore`. Nothing else changes. Request logs contain the request line only, so tokens are not logged.

## 3. Steps, in order

Each step ends with `python3 -m unittest` passing.

1. **Refactor, no new behaviour:** add `state.py`, split out `practice_api.py` and `payloads.py`, and pass `AppState` through `server` and `__main__`. In existing tests, change only how the store is built. All assertions stay as they are, which shows practice mode is unchanged.
2. **Rules and players:** `parse_code`, `players.py`. Test name trimming, 0, 1, 20 and 21 characters, non-strings and control characters.
3. **Duel:** `duel.py` and `test_duel.py`, covering:

   | Case | Result |
   |---|---|
   | Joiner cracks, host misses the reply | Joiner wins, only after the reply |
   | Joiner cracks, host cracks the reply | Draw |
   | Host cracks, joiner had not | Host wins at once |
   | Both miss all 8 | Draw |
   | Joiner cracks on guess 8 | Host still gets guess 8 |
   | Host cracks on guess 8 | Host wins |

   Also: wrong turn, guess before both secrets, secret while waiting or set twice, host joining, third player joining, and a rejected action changing nothing.
4. **Stores and API:** `store.py`, `duel_api.py`, routes and authentication, with `test_duel_api.py`. Cover every endpoint and status code in the contract, the check order above, the lobby dropping joined duels, several duels staying independent, and racing joins and guesses (exactly one succeeds). Play a whole duel and assert that no response before the finish has a `secrets` key, and that the opponent's uncracked code appears nowhere. Use distinct codes so the assertion is meaningful.
5. **Transport:** extend `test_server.py` with a full duel over real HTTP, including the `Authorization` header and a 401.
6. **End-to-end check:** run `PORT=<port> ./run.sh`, play a duel with two tokens and a practice game, and compare with both contracts.
7. **Wrap up:** update `README.md`, move `QUESTIONS.md` and `ANSWERS.md` to `product-answers/M2-*.md`, and reread the contract and answers against the behaviour.

Steps 5 and 6 need a local port. If the sandbox refuses (`Operation not permitted`), they have to run outside it or with `sandbox.network.allowLocalBinding: true`, and until then count as not verified.

## 4. Deliberately left out

Persistence, passwords, expiry, leaving a duel, rate limits, push updates (clients poll `GET /duels/{id}` and `/lobby`) and a web page. Nothing in this milestone asks for them.
