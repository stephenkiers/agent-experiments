# Plan: milestone 1, practice mode

Sources: `BRIEF.md`, `M1.md`, `CONTRACT-M1.md`, `ANSWERS.md`.

## Product rules

| Rule | Value | Source |
|---|---|---|
| Code | 4 pegs from red, blue, green, yellow, orange, purple | M1 |
| Guesses per game | 8 | answer 1 |
| Repeated colours | allowed in secrets and guesses | answers 2, 3 |
| Secret | never sent while in progress; always sent once won or lost, by both the guess response and `GET /games/{id}` | answer 4 |
| Invalid guess | rejected with 400, no turn used | answer 5 |
| Colour input | any letter case accepted; output always lower case | answer 7 |

Answers 6 and 8 to 11, and part of 7, were left to us. We decide:

- Repeating an earlier guess is allowed and uses a turn.
- Spaces around a colour are not trimmed, so `" red "` is invalid.
- Error messages are short plain sentences a child can read.
- `POST /games` takes no settings. Its body is ignored, whatever it holds.
- Every game is kept in memory until the server stops.
- There is no web page. Milestone 1 is the server only.

## Design

Python 3.9 or later, standard library only.

```
run.sh
codeduel/
  __init__.py
  game.py       rules: colours, validation, scoring, one game's state
  registry.py   all games in memory, locking, what may be shown
  api.py        routes and JSON shapes; no sockets
  server.py     HTTP plumbing, PORT, startup
tests/
  __init__.py
  test_game.py  test_registry.py  test_api.py  test_server.py
```

Calls go one way: `server -> api -> registry -> game`.

| Module | Interface | Knows nothing about |
|---|---|---|
| `game` | `score`, `parse_guess`, `random_secret`, `Game`, `Turn`, `Feedback`, `InvalidGuess`, `GameOver` | ids, JSON, HTTP, threads |
| `registry` | `GameRegistry.create/get/guess` returning frozen `GameState`; `UnknownGame` | JSON, HTTP |
| `api` | `handle(registry, method, path, body) -> (status, dict)` | sockets, headers |
| `server` | `make_server(port, registry, host)`, `main()` | game rules |

Why this split, given that later rounds are unknown:

- Rule changes (code length, colours, turn limit) stay in `game`.
- Storage changes (persistence, expiry) stay in `registry`.
- Contract changes stay in `api`.

We do not add interfaces or settings for features nobody has asked for.

### Key decisions

- **Secret visibility lives in one place.** `GameState.secret` is `None` while a game is in progress. `api` adds `"secret"` only when it is not `None`.
- **Concurrency.** The server is threaded. `GameRegistry` holds one lock around every read and change, and returns immutable snapshots. So two guesses sent at once cannot take a game past 8 turns. One lock is enough because each operation is tiny.
- **Error order for a guess:** unknown game (404), then finished game (409), then invalid guess (400). A body that is not JSON counts as an invalid guess, so the same order applies.
- **Testability.** `GameRegistry` takes a `secret_factory`, so tests can fix the secret. There is no way to do this over HTTP.

## Steps

| Order | Ticket | Delivers | Done when |
|---|---|---|---|
| 1 | `tickets/M1-01-game-rules.md` | `game.py` | scoring and validation tests pass |
| 2 | `tickets/M1-02-registry-and-api.md` | `registry.py`, `api.py` | every contract route works through `api.handle` |
| 3 | `tickets/M1-03-http-server.md` | `server.py`, `run.sh` | the contract is met over real HTTP through `./run.sh` |

All tests run from the repository root with `python3 -m unittest`.
