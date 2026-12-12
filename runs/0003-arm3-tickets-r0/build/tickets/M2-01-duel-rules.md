# M2-01: Players and duel rules

## Context

Code Duel is a Mastermind-style code-breaking game for children aged 7 to 12 (`BRIEF.md`). Practice mode (milestone 1) is built. Milestone 2 adds duels between two children (`M2.md`, `CONTRACT-M2.md`). The overall design is `PLAN-M2.md`.

This is the first of three tickets. You build player identity and the logic of one duel. M2-02 adds duel storage and the API; M2-03 connects it to the HTTP server.

Existing code you use and must not change:

- `codeduel/rules.py`: `parse_guess(value) -> tuple` (lower-cases; raises `InvalidGuess` with a child-facing message), `MAX_GUESSES = 8`.
- `codeduel/game.py`: `Game(game_id, secret, max_guesses)` with `submit(raw_guess) -> Turn(guess, feedback)`, `turns`, `status` (`"won"` when cracked), `guesses_left`.

Constraints: Python 3.9 or later, standard library only. No HTTP or JSON in this ticket.

## Deliverables

- `codeduel/players.py`, `codeduel/duel.py`
- `tests/test_players.py`, `tests/test_duel.py`

## `codeduel/players.py`

```python
Player = namedtuple("Player", "id name")
class InvalidName(ValueError): ...            # str(exc) is shown to the child
def parse_name(value: object) -> str: ...

class PlayerStore:
    def register(self, raw_name: object) -> tuple:   # (Player, token); raises InvalidName
    def find(self, token: str):                      # Player, or None
```

- `parse_name` requires a string, strips it with `str.strip()`, and requires 1 to 20 characters (Python `len`) after stripping. Reject any character in Unicode category `Cc` or `Cs`, and a name with no visible character (none that is both `isprintable()` and not `isspace()`). Accents and emoji are fine, including emoji joined with U+200D. Message for every failure: `Pick a name with 1 to 20 characters.`
- Duplicate names are allowed and give different players.
- `id` is `uuid.uuid4().hex`. The token is `secrets.token_urlsafe(32)`, a separate value.
- The store has its own `threading.Lock`. Players are never removed.

## `codeduel/duel.py`

```python
class DuelConflict(Exception): ...            # becomes HTTP 409; str(exc) is shown to the child

class Duel:
    def __init__(self, duel_id: str, host: Player, max_guesses: int = MAX_GUESSES): ...
    # attributes: id, host, max_guesses
    players          # [host] or [host, joiner]
    status           # "waiting" | "setup" | "in_progress" | "finished"
    turn             # player id while in_progress, else None
    winner           # player id of the winner, else None
    draw             # True only for a finished duel with no winner
    def has_player(self, player_id) -> bool
    def join(self, player: Player) -> None
    def set_secret(self, player_id, raw_secret: object) -> None
    def guess(self, player_id, raw_guess: object) -> Turn
    def secret_of(self, player_id)    # tuple or None
    def turns_of(self, player_id)     # that player's guesses, oldest first (may be empty)
    def guesses_left(self, player_id) -> int
```

The caller (M2-02) makes sure that `player_id` belongs to the duel for every method except `join`.

### Rules

- `waiting` until someone joins, `setup` until both secrets are set, then `in_progress`.
- Each player guesses the **other** player's secret. When the second secret is set, create one `Game` per guesser with the opponent's secret; this reuses scoring and the limit of 8 guesses each.
- The **joiner guesses first**, then turns alternate.
- A round is complete when both players have made the same number of guesses. The duel is `finished` when a round is complete and either someone has cracked the code or both have no guesses left. So:
  - joiner cracks it: the host still gets one guess (`in_progress`, `turn` = host, no winner yet). Host cracks too: draw. Otherwise the joiner wins.
  - host cracks it (the joiner did not): the host wins at once.
  - nobody cracks it in 8 guesses each: draw.
- Derive `status`, `turn`, `winner` and `draw` from the secrets and guesses. Do not store them.

### Errors

A failed call changes nothing. Check state before validating the code.

| Call | Case | Raises |
|---|---|---|
| `join` | caller is the host | `DuelConflict("You can't join your own duel.")` |
| `join` | not waiting | `DuelConflict("Someone else already joined this duel.")` |
| `set_secret` | waiting | `DuelConflict("Wait for another player to join.")` |
| `set_secret` | caller's secret already set (in any later status) | `DuelConflict("Your secret code is already locked in.")` |
| `guess` | waiting or setup | `DuelConflict("The duel hasn't started yet.")` |
| `guess` | finished | `DuelConflict("This duel is over.")` |
| `guess` | not the caller's turn | `DuelConflict("It's not your turn yet.")` |
| `set_secret`, `guess` | invalid code | `rules.InvalidGuess`, from `parse_guess` |

A secret is locked once set, even if the other player has not set theirs.

## Acceptance criteria

`python3 -m unittest` passes, with tests covering:

- each status change, and `players` order (host first);
- the joiner moves first; turns alternate; an invalid guess keeps the turn;
- each player's guess is scored against the other's secret (use different secrets);
- joiner wins after the host's failed reply; draw when the host replies correctly; host wins at once; draw after 8 guesses each;
- joiner cracks on guess 8 and the host still gets guess 8;
- every row of the error table;
- names: trimmed, 1 and 20 accepted, empty, spaces only, 21, non-string, control character and lone surrogate rejected, emoji accepted;
- `find` returns the right player, and `None` for an unknown token or a player id.
