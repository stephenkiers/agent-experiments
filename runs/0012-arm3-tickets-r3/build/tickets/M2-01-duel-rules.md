# M2-01: duel rules and state

## Context

Code Duel is a Mastermind-style game for children aged 7 to 12. Practice mode (milestone 1) is
built. Milestone 2 adds duels: two children each set a secret code and take turns guessing the
other's. See `M2.md`, `CONTRACT-M2.md` and `PLAN-M2.md`. Python 3.9 or later, **standard library
only**.

This ticket is pure logic: no HTTP, storage or locks. M2-02 and M2-03 build on these names, so keep
them.

Already there, in `codeduel/rules.py` (do not change): `MAX_GUESSES` (8),
`score(secret, guess) -> Feedback(exact, partial)`, `parse_guess(raw) -> tuple`.

## Deliverables

- `codeduel/players.py`
- `codeduel/duel.py`
- `tests/test_players.py`, `tests/test_duel.py`

## `codeduel/players.py`

```python
Player = namedtuple("Player", "id name")
MAX_NAME_LENGTH = 20
class InvalidName(ValueError): ...
def parse_name(raw) -> str
```

`parse_name` takes any decoded JSON value. It returns the name with surrounding whitespace removed
(`str.strip()`), or raises `InvalidName("Pick a name with 1 to 20 characters.")`. It must never
raise anything else. Reject when:

- `raw` is not a string;
- the trimmed name is empty or longer than 20 code points;
- it has a character in Unicode category `Cc`, `Cs`, `Zl` or `Zp`, or a text-direction control
  (U+202A to U+202E, U+2066 to U+2069);
- it has no visible character, meaning none whose category starts with `L`, `N`, `P` or `S`.

Letters from any language and emoji (including joined emoji that use U+200D) are allowed. Use
`unicodedata.category`.

## `codeduel/duel.py`

```python
WAITING, SETUP, IN_PROGRESS, FINISHED = "waiting", "setup", "in_progress", "finished"
class NotAllowed(Exception): ...
class Seat:
    # player (Player), secret (tuple or None), history: list of (guess tuple, Feedback), oldest first
class Duel:
    def __init__(self, duel_id, host, max_guesses=rules.MAX_GUESSES)
    # attributes: id, max_guesses, seats ([host seat], then [host seat, joiner seat])
    # properties: status, turn, winner, draw
    def seat(self, player_id)                 # Seat or None
    def guesses_left(self, player_id) -> int  # max_guesses - that player's guesses
    def can_join(self, player_id) -> bool
    def join(self, player)
    def can_set_secret(self, player_id) -> bool
    def set_secret(self, player_id, code)     # code already validated by parse_guess
    def can_guess(self, player_id) -> bool
    def add_guess(self, player_id, guess) -> Feedback   # guess already validated
```

`join`, `set_secret` and `add_guess` raise `NotAllowed`, changing nothing, when the matching
`can_` method is False. Store only the seats; compute `status`, `turn`, `winner` and `draw` from
them each time.

| status | when |
|---|---|
| `waiting` | only the host |
| `setup` | two players, at least one secret missing |
| `in_progress` | both secrets set, no result yet |
| `finished` | there is a result |

- `can_join`: status is `waiting` and the player is not the host.
- `can_set_secret`: status is `setup`, the player has a seat and has no secret yet. A secret is
  locked once set. Either player may set first.
- `can_guess`: status is `in_progress` and `turn == player_id`.
- `add_guess` scores the guess against the **other** player's secret.

### Turns and result (product decisions)

- The **joiner** guesses first, then they alternate. `turn` is the joiner's id when both have made
  the same number of guesses, otherwise the host's id. It is `None` unless status is `in_progress`.
- A result exists only when both have made the same number of guesses (a finished round):
  - exactly one has cracked the other's code with their last guess: that player wins;
  - both have: draw;
  - neither has and both have made `max_guesses`: draw.
- So a joiner who cracks the code does not end the duel yet; the host still gets their guess, even
  if it is the 8th. A host who cracks it ends the duel at once.
- `winner` is a player id or `None`; `draw` is a bool. Both are `None`/`False` until finished, and
  a draw has `winner` `None`.

## Tests and acceptance

`python3 -m unittest discover` passes, covering:

- every `parse_name` rule, including 20 and 21 characters, spaces only, `"\n"` inside a name, a
  zero-width-only name, a non-Latin name and an emoji name
- each status, and every case where a `can_` method is False, with nothing changed
- the joiner moves first and turns alternate
- joiner cracks and host misses (joiner wins, only after the host's guess)
- both crack in the same round (draw)
- joiner misses and host cracks (host wins at once)
- both use 8 guesses without cracking (draw)
- a win on the 8th round, including the joiner cracking on the 8th and the host still guessing
- feedback is scored against the opponent's secret (give the two players different secrets)
