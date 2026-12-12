# Milestone 2 plan: duels

Two children, each on their own device, set secret codes and take turns cracking each other's. We
add the endpoints in `CONTRACT-M2.md`, in Python 3 (3.9 or later), standard library only, with
state in memory. Practice mode does not change.

## Product decisions

From the product owner:

- Each player has **8** guesses.
- The player who **joined** takes the first turn.
- A round is one guess by the joiner, then one by the host. The result is decided only at the end of
  a round:
  - only one player has cracked the other's code: that player wins;
  - both have cracked it: draw;
  - neither has, and both have used 8 guesses: draw.
- So if the joiner cracks the code, the host still gets their guess. If the host cracks it, the duel
  ends at once, because the joiner has already had their guess in that round.
- A secret code is locked once set.

Left to us, decided here:

- A child may be in any number of duels at once.
- There is no leaving, cancelling or timeout. Abandoned duels stay until the server restarts.
- Two players may have the same name.
- Names are trimmed, then must be 1 to 20 characters. See "Names" below.
- No rude-word filter.

## Secrecy

- No response carries a `secret` or `secrets` field before the duel is finished, not even the
  caller's own secret.
- One case needs care. When the joiner cracks the code, the host still has a turn, and the duel
  state shows the joiner's winning guess (4 exact), which equals the host's secret. We show it: the
  contract says both players see each other's guesses, only the two players can read the state, and
  both already know that code. The joiner's secret, which the host is still guessing, stays hidden.
- `playerId` is public. `token` is returned only by `POST /players`.

## Design

```
run.sh -> codeduel/__main__.py   wires the parts (unchanged unless noted)
            codeduel/server.py    HTTP; now passes the Authorization header on
            codeduel/api.py       routing, authentication, practice and player endpoints
            codeduel/duel_api.py  new: duel endpoints, checks, response shapes
            codeduel/replies.py   new: helpers shared by api.py and duel_api.py
            codeduel/store.py     GameStore, plus new PlayerStore and DuelStore
            codeduel/duel.py      new: one duel: seats, turns, result
            codeduel/players.py   new: Player and name validation
            codeduel/game.py      practice game (unchanged)
            codeduel/rules.py     colours, parsing, scoring (unchanged)
```

Calls go downwards only. `duel.py` has no locks, HTTP or JSON. A secret is parsed with
`rules.parse_guess` and scored with `rules.score`, so duels and practice share one definition of a
valid code.

### Interfaces

```python
# players.py
Player = namedtuple("Player", "id name")
MAX_NAME_LENGTH = 20
class InvalidName(ValueError)                 # str(error) is shown to children
parse_name(raw: object) -> str                # trimmed name, or raises InvalidName

# duel.py
WAITING, SETUP, IN_PROGRESS, FINISHED = "waiting", "setup", "in_progress", "finished"
class NotAllowed(Exception)
class Seat:     player: Player; secret: tuple | None; history: list of (guess, Feedback)
class Duel:
    __init__(duel_id, host: Player, max_guesses=rules.MAX_GUESSES)
    id, max_guesses
    seats                                     # [host] or [host, joiner]
    status, turn, winner, draw                # derived from seats, never stored
    seat(player_id) -> Seat | None
    guesses_left(player_id) -> int
    can_join(player_id) / can_set_secret(player_id) / can_guess(player_id) -> bool
    join(player), set_secret(player_id, code), add_guess(player_id, guess) -> Feedback
                                              # raise NotAllowed when the can_ check is False

# store.py
class PlayerStore:
    create(name) -> (Player, token)
    find(token) -> Player | None
class DuelStore:
    create(host)                              # context manager: yields the new Duel, lock held
    open(duel_id)                             # context manager: yields Duel or None, lock held
    waiting() -> list of (duel_id, host Player), oldest first

# api.py
class Api:
    __init__(games: GameStore, players: PlayerStore = None, duels: DuelStore = None)
    handle(method, path, body, authorization: str = None) -> (status, payload)

# duel_api.py
class DuelApi:
    __init__(duels: DuelStore)
    routes                                    # (pattern, method, action(player, body, *groups))
```

The defaults in `Api.__init__` and `handle` keep milestone 1 callers and tests working unchanged.

### Order of checks

1. Path and method (404 page, 405), as now.
2. Token (401). This comes before duel lookup, so strangers cannot probe duel ids.
3. Duel exists (404).
4. Caller is one of the players (403; not for join).
5. State and turn allow the action (409).
6. Body is valid (400).

A rejected request changes nothing.

### Names

`parse_name` requires a string, trims surrounding whitespace, and requires 1 to 20 characters
(code points). It rejects control characters, line and paragraph separators, lone surrogates,
text-direction overrides, and names with no visible character. Letters from any language and emoji
are allowed.

### Concurrency

The server is threaded. `DuelStore` has one lock, held across check, change and response building,
so two joins cannot both succeed and one turn cannot be played twice. A new duel is visible in the
lobby as soon as it is stored, so `create` also holds the lock while the 201 response is built.
`PlayerStore` has its own lock. No network I/O happens under either.

Devices learn of changes by polling `GET /lobby` and `GET /duels/{id}`.

## Steps, in order

1. Duel rules, with unit tests (`tickets/M2-01-duel-rules.md`).
2. Players and authentication, end to end (`tickets/M2-02-players-and-auth.md`).
3. Duel store and endpoints, end-to-end tests, README (`tickets/M2-03-duel-endpoints.md`).

Milestone 2 is done when `python3 -m unittest discover` passes, the milestone 1 tests pass
unmodified, and every item in both contracts works against `PORT=<port> ./run.sh`.

## Out of scope

Persistence, accounts and passwords, expiry of players or duels (memory grows until restart),
leaving a duel, a web page, HTTPS (tokens cross the local network in plain text).
