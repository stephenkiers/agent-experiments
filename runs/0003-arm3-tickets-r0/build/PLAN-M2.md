# Milestone 2 implementation plan: duels

Sources: `BRIEF.md`, `M2.md`, `CONTRACT-M2.md`, `ANSWERS.md` (answers to `QUESTIONS.md`).

## Product rules

| Topic | Rule | Source |
|---|---|---|
| Code | As practice mode: 4 pegs, 6 colours, repeats allowed, any letter case in, lower case out | contract, M1 |
| Guess limit | 8 for each player | answers 1, 4 |
| Who goes first | The player who **joined**, then turns alternate | answer 2 |
| First player cracks the code | The host still gets their guess in that round. Host cracks it too: draw. Otherwise the joiner wins | answer 3 |
| Host cracks the code first | The host wins at once (the joiner has had the same number of turns) | follows from answer 3 |
| Nobody cracks it in 8 each | Draw | answers 1, 4 |
| Secrets | Locked once set. Set only in `setup` | answer 5, contract |
| Names | Spaces at both ends removed, then 1 to 20 characters. Duplicates allowed. Emoji and accents allowed. No word filter | our call (6) |
| Duels per player | No limit | our call (7) |
| Leaving, abandoned duels | No leave or cancel, no timeouts. Everything is kept until the server stops | our call (8) |
| Invalid guess or secret | `400`, nothing changes, the caller keeps the turn | as M1 |

Practice mode does not change.

## Design

Python 3.9 or later, standard library only. Duels sit beside practice mode and share its rules.

```
server.py ─┬─> duel_api.py ─┬─> duel_store.py ──> duel.py ──> game.py ──> rules.py
           │                ├─> players.py
           │                └─> payloads.py
           └─> api.py (practice) ──> store.py ──> game.py
                    └─> payloads.py
```

| Module | Change | Holds |
|---|---|---|
| `rules.py`, `game.py`, `store.py` | none | |
| `players.py` | new | player identity: name rules, tokens, its own lock |
| `duel.py` | new | one duel: joining, secrets, turns, result. Pure |
| `duel_store.py` | new | duels in memory, one lock |
| `payloads.py` | new | JSON helpers shared by both APIs, moved out of `api.py` |
| `duel_api.py` | new | duel routes, authentication, response shapes, status codes |
| `api.py` | uses `payloads.py` | practice routes, same behaviour |
| `server.py` | small | passes the `Authorization` header, tries `duel_api` then `api` |

### How the modules talk

- `server` calls `duel_api.handle(players, duels, method, path, body, authorization)`. It returns `(status, payload)`, or `None` if the path is not a duel route. On `None` the server calls `api.handle(store, method, path, body)` as before.
- `duel_api` turns the token into a `Player`, opens the duel under the store's lock, checks membership, calls one `Duel` method and builds the response before releasing the lock.
- `Duel` uses one `Game` per guesser, aimed at the opponent's secret. Parsing, scoring and the guess limit are therefore the practice-mode code.

### Choices and reasons

- **A separate duel API.** `api.handle`, `GameStore` and their tests stay as they are, which protects practice mode.
- **Status, turn, winner and draw are derived** from the secrets and guesses, never stored. The joiner moves first, so a round is complete when both have made the same number of guesses. The duel is finished when a round is complete and either somebody has cracked the code or the guesses are used up. This one rule covers the last-reply round.
- **One lock for all duels**, as for games. It makes two simultaneous joins or guesses safe, and the work under it is tiny.
- **Players are apart from duels**, because accounts and passwords are likely to replace them ("no accounts or passwords yet").
- **The token and `playerId` are different values.** `playerId` is shown to others; the token is returned only by `POST /players`.

### Behaviour the contract leaves open

- Check order: unknown path (404), token (401), unknown duel (404), not a player (403), state (409), body (400). Joining has no 403.
- Setting a secret while `waiting` is `409`.
- `POST /duels` and join ignore their bodies.
- The lobby is oldest first and includes the caller's own waiting duels.
- Clients learn of changes by polling `GET /duels/{id}`.

### A point to know about secrets

If the joiner cracks the code, the duel stays `in_progress` for the host's last guess, and the joiner's winning guess (equal to the host's secret) is visible in the state, as the contract requires for all guesses. Only the two players can read that state, and both already know this code. The joiner's secret stays hidden. No `secrets` key appears until `finished`.

## Steps, in order

| Ticket | Delivers | Depends on |
|---|---|---|
| `tickets/M2-01-duel-rules.md` | `players.py`, `duel.py` | nothing |
| `tickets/M2-02-duel-api.md` | `duel_store.py`, `payloads.py`, `duel_api.py` | M2-01 |
| `tickets/M2-03-http-duels.md` | `server.py` wiring, end-to-end tests, `README.md` | M2-02 |

Milestone 2 is done when `PORT=<port> ./run.sh` serves every endpoint in `CONTRACT-M1.md` and `CONTRACT-M2.md` with the rules above, and `python3 -m unittest` passes.

## Out of scope

Accounts, passwords, leaving or cancelling a duel, timeouts, push updates, persistence, a web page.
