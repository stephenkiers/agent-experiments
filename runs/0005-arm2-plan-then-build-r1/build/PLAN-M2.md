# Plan: milestone 2, duels

Builds `CONTRACT-M2.md` on top of the milestone 1 code. Practice mode does not change.

## 1. Product decisions

| Topic | Decision | Source |
|---|---|---|
| Guess limit | 8 for each player | product owner |
| First turn | the player who joined | product owner |
| A player cracks the code | the round is completed: both players get the same number of guesses | product owner |
| Both crack it in the same round | draw | product owner |
| Neither cracks it in 8 guesses | draw | product owner |
| Secret once set | locked | product owner |
| Several duels at once | no limit, including several waiting duels | our call |
| Abandoned duels | no time limits; kept until the server stops | our call |
| Names | outer spaces removed, then 1 to 20 characters; duplicates allowed; no word filter | our call |
| Repeated colours, letter case, invalid guess | as in practice (any case, rejected input keeps the turn) | milestone 1 |

On several waiting duels, `QUESTIONS.md` suggested allowing only one. We drop that: the contract gives `POST /duels` no error for it.

So, with the joiner guessing first:

- Joiner cracks it: the duel stays `in_progress` and the host gets one more guess. If the host cracks it too, it is a draw, otherwise the joiner wins.
- Host cracks it (and the joiner has not): the round is already complete, so the host wins at once.

### One reading of the contract to note

While the host takes that last guess, the state shows the joiner's winning guess with 4 exact. That guess equals the host's secret. We show it, because the contract says both players see each other's guesses and feedback, and only two people can see it: the joiner who made it and the host who chose the secret. Neither learns a secret they did not already know. `secrets` is still sent only when the duel is finished. If "no response may reveal any secret" is meant literally, the alternative is to leave that one record out of the state until the duel ends.

## 2. Design

```
codeduel/
  __main__.py   CHANGED  new default HOST
  server.py     CHANGED  passes the Authorization header on
  api.py        CHANGED  single entry point: routing, practice endpoints, errors to status codes
  duel_api.py   NEW      player and duel endpoints, duel JSON shapes
  http_json.py  NEW      shared helpers: BadRequest, error, read_field, feedback_view
  duel.py       NEW      one duel: state and transitions
  players.py    NEW      players and tokens in memory
  duel_store.py NEW      all duels in memory, thread safe
  rules.py      CHANGED  parse_code can name what it is parsing
  game.py, store.py  unchanged
```

Dependencies point one way:

```
__main__ -> server -> api -> store -> game -> rules
                       |
                       +-> duel_api -> players
                                    -> duel_store -> duel -> rules
```

`duel.py` reuses the `Record` class from `game.py`. `api` and `duel_api` both use `http_json`, which keeps `duel_api` from importing `api`.

### players.py

- `Player(id, name)`, immutable. It does not hold the token, so a player object can never leak it into a response.
- `PlayerStore.register(raw_name) -> (player, token)`. Validates the name (raises `InvalidName`). `id` is `uuid4().hex`; the token is `secrets.token_urlsafe(32)`.
- `PlayerStore.by_token(token) -> Player or None`.
- Has its own lock.

### duel.py

`Duel` holds `id`, `max_guesses` and a list of one or two seats. A `Seat` holds a player, a secret (or none) and that player's guess records. Seat 0 is the host.

Only those facts are stored. The rest is derived, so it cannot disagree with them:

| Property | Rule, checked in this order |
|---|---|
| `status` | one seat: `waiting`. A secret missing: `setup`. Both seats have the same number of guesses, and someone has cracked it or that number is 8: `finished`. Otherwise `in_progress`. |
| `turn` | `null` unless `in_progress`. Equal guess counts: the joiner. Otherwise the host. |
| `winner` | if `finished` and exactly one seat cracked it, that player. Otherwise `null`. |
| `draw` | `finished` and no winner. |

Transitions. Each checks everything before changing anything:

- `join(player)`: needs `waiting` and a player who is not the host, else `Conflict`.
- `set_secret(player, raw)`: needs `setup` and no secret yet for this player, else `Conflict`. Then parse.
- `guess(player, raw)`: needs `in_progress` and this player's turn, else `Conflict`. Then parse, score against the other seat's secret and append.

`duel.py` also raises `NotAPlayer` when asked for the seat of an outsider.

### duel_store.py

- `create(host)` makes a duel with a `uuid4().hex` id.
- `locked(duel_id)` yields the duel while holding one lock, or raises `UnknownDuel`. All reads and writes, including building the response, happen inside it. So two children cannot both join, and two requests cannot both take one turn.
- `waiting()` returns the lobby entries, oldest first, built under the same lock.

`GameStore` is left as it is. The two stores are similar, but sharing code would mean changing working practice code for about ten lines.

### api.py and duel_api.py

- `Api(store, players=None, duels=None)`; missing stores are created empty. Existing calls and tests keep working.
- `Api.handle(method, path, body, authorization=None)`.
- `api.py` handles `/health` and `/games` as now, and passes player, lobby and duel routes to `DuelApi`. It turns all domain errors into status codes.
- `DuelApi` authenticates in one helper, used by every route except `POST /players`.
- One function, `duel_view`, builds the duel state and is the only place `secrets` is added.

| Request | Success | Errors, in the order checked |
|---|---|---|
| `POST /players` | `201` `playerId`, `token`, `name` | `400` |
| `POST /duels` | `201` state | `401` |
| `GET /lobby` | `200` `duels` | `401` |
| `POST /duels/{id}/join` | `200` state | `401`, `404`, `409` |
| `POST /duels/{id}/secret` | `200` state | `401`, `404`, `403`, `409`, `400` |
| `POST /duels/{id}/guesses` | `200` `feedback`, `status`, `turn`, `guessesLeft` | `401`, `404`, `403`, `409`, `400` |
| `GET /duels/{id}` | `200` state | `401`, `404`, `403` |

- As in practice mode, a state conflict is reported before a bad body.
- The header must be `Bearer <token>`; the word `Bearer` is accepted in any case.
- `POST /duels` and join ignore their bodies. Extra body keys are ignored.
- `guessesLeft` is the caller's own.
- Unknown paths and methods stay `404`, with or without a token.
- A joiner who tries to join again, or an outsider joining a full duel, gets `409`.

### rules.py

`parse_code(value, what="guess")`, so a bad secret gets an error that says "secret" and practice messages stay the same.

### server.py and __main__.py

- `server` passes `self.headers.get("Authorization")` to `handle`.
- The default `HOST` changes from `127.0.0.1` to `0.0.0.0`. With the old default, a second child's device cannot connect. `HOST` still overrides it.

This makes the server reachable by anyone on the local network, over plain HTTP, so tokens can be read by someone watching that network. That fits this milestone (same network, no accounts). It should not be exposed to the internet.

## 3. A duel, end to end

1. Ann and Ben each `POST /players` and keep their token.
2. Ann: `POST /duels`. Status `waiting`.
3. Ben: `GET /lobby`, then `POST /duels/{id}/join`. Status `setup`.
4. Each: `POST /duels/{id}/secret`. After the second one, status `in_progress` and `turn` is Ben.
5. Ben and Ann take turns with `POST /duels/{id}/guesses`. The waiting child polls `GET /duels/{id}` to see whose turn it is.
6. Once a round ends with a cracked code or 8 guesses each, status is `finished` and the state carries `winner` or `draw`, and `secrets`.

## 4. Steps, in order

Each step includes its tests and ends with `python3 -m unittest discover -s tests` passing. Existing tests are not edited.

1. **Shared helpers:** move them from `api.py` to `http_json.py`, and add the `what` argument to `parse_code`. No change in behaviour.
2. **players.py.** Tests: names that are trimmed, empty, only spaces, 20 and 21 characters, or not a string; duplicates; distinct ids and tokens; unknown token.
3. **duel.py.** Tests:
   - statuses from `waiting` to `finished`, and the joiner moving first;
   - each `Conflict`, and that rejected input changes nothing;
   - joiner cracks and host misses (joiner wins); both crack in one round (draw); host cracks (host wins); neither in 8 each (draw);
   - joiner cracks on guess 8 and the host still gets guess 8.
4. **duel_store.py.** Tests: unknown id, lobby lists only waiting duels, many threads joining one duel give exactly one joiner, many threads guessing respect the turn order.
5. **duel_api.py and api.py.** Tests for every row of the table, the error order, and `403` for outsiders. One test plays whole duels and checks that before `finished` no response has a `secrets` field or a player's secret, apart from the cracking guess described in section 1. It uses secrets and guesses chosen not to coincide by accident.
6. **server.py and `__main__.py`.** Tests over real HTTP: a full duel with two tokens, `401` without one, and many duels played in parallel without affecting each other.
7. **Final check:** run `PORT=<port> ./run.sh` and walk through both contracts with `curl`.

Steps 6 and 7 need permission to listen on a local port. If the sandbox refuses, report them as not run.

## 5. Left out on purpose

No web page, database, accounts, passwords, leaving or cancelling a duel, time limits, rematch, push updates or rate limits. Players, tokens and duels stay in memory until restart, so memory grows with use.
