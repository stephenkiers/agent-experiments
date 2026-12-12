# Milestone 2 plan: duels

Sources: `BRIEF.md`, `M2.md`, `CONTRACT-M2.md`, `CONTRACT-M1.md`, `QUESTIONS.md`, `ANSWERS.md`,
`PLAN-M1.md`. Python 3.9 or later, standard library only.

## Product rules

From the product owner (`ANSWERS.md`):

- 8 guesses each. If neither cracks the code, it is a draw.
- **The player who joined guesses first**, not the host.
- A round is the joiner's guess and then the host's. If the joiner cracks the code, the host still
  gets the guess of that round. Both crack it: draw. Only one does: that player wins.
- A secret is locked once set.

Left to us, and decided here:

- A secret can be set only while the duel is in `setup` (not while `waiting`).
- No time limit, no cancelling, no forfeit. Abandoned and waiting duels stay until the server
  restarts.
- A player may be in any number of duels.
- Names need not be unique.
- Spaces are removed from the ends of a name, then it must be 1 to 20 characters. Control
  characters and line breaks are refused, as is a name with nothing visible in it. There is no word
  filter; letters of any language, emoji and symbols are fine.
- The lobby lists all waiting duels, oldest first, including the caller's own.

## Modules

```
codeduel/__main__.py    reads PORT, builds the App, listens on all interfaces
codeduel/server.py      HTTP only; now passes the Authorization header on
codeduel/app.py         NEW  App: the stores, shared by all requests
codeduel/api.py         entry point: health and practice routes, hands the rest to duel_api
codeduel/apiutil.py     NEW  errors, body parsing, feedback JSON, token check
codeduel/duel_api.py    NEW  /players, /lobby, /duels routes and response shapes
codeduel/players.py     NEW  name rules, players and their tokens
codeduel/duel.py        NEW  one duel: joining, secrets, turns, result, what is visible
codeduel/duel_store.py  NEW  all duels, by id
codeduel/store.py, game.py   practice mode, unchanged
codeduel/rules.py       unchanged except the wording of errors for a secret
```

Calls go one way:

```
server -> api ---------> store -> game -> rules
              \-> duel_api -> players
                          \-> duel_store -> duel -> rules
```

`duel` reuses `game.Turn` (a guess and its feedback). `api`, `duel_api` and `apiutil` work only
with plain values and snapshots.

| Call | Returns or raises |
| --- | --- |
| `api.handle(app, method, path, body, authorization=None)` | `(status_code, dict)` |
| `apiutil.authenticate(players, authorization)` | `Player`, or `None` |
| `players.parse_name(value)` | cleaned name, or raises `InvalidName` |
| `PlayerStore.register(name)` | `(Player, token)` |
| `PlayerStore.by_token(token)` | `Player`, or `None` |
| `DuelStore.create(host)` / `get(id)` / `waiting()` | `Duel` / `Duel` or `None` / list of `DuelSnapshot` |
| `Duel.join`, `set_secret`, `guess` | `DuelSnapshot` after the change, or raises `DuelConflict` |
| `Duel.has_player(id)`, `snapshot()` | `bool`, `DuelSnapshot` |

## Design points

- **Secrets.** As in milestone 1, visibility lives in the snapshot: every secret in a
  `DuelSnapshot` is `None` until the duel is finished, so the API cannot leak one. A cracking guess
  is visible in the history while the host takes the last turn. It shows the host their own secret,
  only the two players can see it, and the contract requires guesses to be shown.
- **Concurrency.** Each `Duel` has a lock. Each change and the snapshot describing it happen under
  one hold, so two joiners or two quick guesses cannot both succeed. Stores have their own locks.
- **Identity.** `playerId` is public. The token is separate, random
  (`secrets.token_urlsafe(32)`) and returned once, by `POST /players`.
- **Network.** Children use their own devices, so `__main__` now binds `0.0.0.0`.
  `create_server` still defaults to `127.0.0.1` for tests.
- **Accepted limits.** Plain HTTP on a local network: someone able to watch the traffic could copy
  a token. No rate limit, and players and duels are never removed. Revisit with accounts or
  persistence.
- **Clients** learn of the other player's actions by polling `GET /duels/{id}` and `GET /lobby`.

## Error order

Duel endpoints check in this order, and the first failure answers:

1. Missing or unknown token: `401`.
2. Unknown duel: `404`.
3. Caller not in the duel (not for join): `403`.
4. Body or code not valid: `400`.
5. Not allowed in the current state: `409`.

Unknown paths and methods stay `404`, with or without a token.

## Steps, in order

| Ticket | Delivers | Done when |
| --- | --- | --- |
| `tickets/M2-01-players.md` | `App`, players, tokens, `POST /players`, network binding | registration works; practice tests still pass |
| `tickets/M2-02-duel-rules.md` | `duel.py`, `duel_store.py` | state, turn, result, secrecy and concurrency tests pass |
| `tickets/M2-03-duel-http.md` | the lobby and duel endpoints | a whole duel plays over real HTTP as in the contract |

Test command: `python3 -m unittest discover -s tests -t .`
