# Milestone 1 plan: practice mode

Sources: `BRIEF.md`, `M1.md`, `CONTRACT-M1.md`, `ANSWERS.md`. Python 3.9 or later, standard library only.

## Product rules

From the product owner (`ANSWERS.md`):

- 8 guesses per game.
- Colours may repeat, in secrets and in guesses.
- An invalid guess is rejected and does not use a turn.
- Colour names are accepted in any letter case and always sent back in lower case.
- The secret is never sent while a game is in progress. It is always sent once the game is
  finished (won or lost), in both the guess response and the game state.

Left to us, and decided here:

- Surrounding spaces (`" red "`) make a colour invalid.
- Repeating an earlier guess is allowed and uses a turn.
- Games stay in memory until the server restarts. No expiry and no limit on their number.
- Error messages are short plain English, written for the developer of the client.

## Modules

```
run.sh                 starts `python3 -m codeduel`
codeduel/__main__.py   reads PORT, starts the server
codeduel/server.py     HTTP only: sockets, headers, reading the body, writing JSON
codeduel/api.py        routes, request parsing, status codes, response shapes
codeduel/store.py      all games, by id
codeduel/game.py       one game: history, turn limit, status, when the secret is visible
codeduel/rules.py      colours, secret generation, guess validation, scoring (pure)
tests/                 unittest
```

Calls go one way: `server -> api -> store -> game -> rules`. `api` also uses `rules` to validate
guesses and `game` for its exception.

| Call | Returns or raises |
| --- | --- |
| `rules.make_secret()` | tuple of 4 colours |
| `rules.parse_guess(value)` | tuple of 4 lower-case colours, or raises `rules.InvalidGuess` |
| `rules.score(secret, guess)` | `Feedback(exact, partial)` |
| `store.GameStore().create()` | a new `game.Game` |
| `store.GameStore().get(id)` | a `Game`, or `None` |
| `Game.guess(colours)` | `Snapshot` after the turn, or raises `game.GameFinished` |
| `Game.snapshot()` | `Snapshot` |
| `api.handle(store, method, path, body)` | `(status_code, dict)` |

## Design points

- **Secret visibility lives in one place.** `Snapshot.secret` is `None` while the game is in
  progress. `api` only ever sees snapshots, so it cannot leak the secret early.
- **Concurrency.** The server is threaded. Each `Game` has a lock, so two simultaneous guesses
  cannot exceed the limit, and a response always describes one consistent moment. The store has its
  own lock.
- **HTTP is separate from behaviour.** `api.handle` takes and returns plain values, so almost
  everything is testable without opening a port.
- **Room to change.** Code length, colours and guess limit are constants in `rules.py`. A later
  need for persistence replaces `store.py`; game changes made after `get` would then also need a
  save step. Nothing is built for this now.
- **Server.** Binds `127.0.0.1`, so it is reachable only from the same machine.

## Error order for `POST /games/{id}/guesses`

1. Unknown game: `404`.
2. Body or guess not valid: `400`.
3. Game already finished: `409`.

## Steps, in order

| Ticket | Delivers | Done when |
| --- | --- | --- |
| `tickets/M1-01-rules.md` | `rules.py`, test layout | scoring and validation tests pass |
| `tickets/M1-02-games.md` | `game.py`, `store.py` | turn limit, status, secret and concurrency tests pass |
| `tickets/M1-03-http.md` | `api.py`, `server.py`, `__main__.py`, `run.sh` | contract works over real HTTP |

Test command: `python3 -m unittest discover -s tests -t .`
