# M1-01: game rules and game state

## Context

Code Duel is a Mastermind-style game for children aged 7 to 12. The computer picks a secret code of
4 pegs from 6 colours and the player guesses until they crack it or run out of guesses. See
`BRIEF.md` and `PLAN-M1.md`. Python 3.9 or later, **standard library only**.

This is the first ticket, so there is no code yet. It covers pure logic only: no HTTP, no storage.
M1-02 builds on the interfaces below, so keep their names and signatures.

## Deliverables

- `codeduel/__init__.py`
- `codeduel/rules.py`
- `codeduel/game.py`
- `tests/__init__.py`, `tests/test_rules.py`, `tests/test_game.py`
- `.gitignore` covering `__pycache__/`

## `codeduel/rules.py`

```python
COLOURS = ("red", "blue", "green", "yellow", "orange", "purple")
CODE_LENGTH = 4
MAX_GUESSES = 8
class InvalidGuess(ValueError): ...
Feedback = namedtuple("Feedback", "exact partial")
parse_guess(raw) -> tuple
score(secret, guess) -> Feedback
random_secret() -> tuple
```

`parse_guess` takes any decoded JSON value and returns a tuple of 4 lower-case colour names.

- Any letter case is accepted (`"Red"`, `"BLUE"`).
- Spaces are **not** trimmed: `" red"` is invalid.
- Repeated colours are allowed.
- Otherwise it raises `InvalidGuess`. It must never raise anything else, whatever the input (None,
  number, string, object, nested list, non-string items).

Children see the message (`str(error)`), so use these:

| Problem | Message |
|---|---|
| not a list, or not exactly 4 items | `Pick exactly 4 colours.` |
| an item is not one of the colours | `Use only these colours: red, blue, green, yellow, orange, purple.` |

`score`: `exact` is the number of positions where guess and secret match. `partial` is the sum over
colours of `min(count in secret, count in guess)`, minus `exact`. Each peg is counted at most once.

`random_secret` picks 4 colours independently (repeats allowed) using the `secrets` module.

## `codeduel/game.py`

```python
IN_PROGRESS, WON, LOST = "in_progress", "won", "lost"
class GameFinished(Exception): ...
class Game:
    def __init__(self, game_id, secret, max_guesses=MAX_GUESSES)
    # attributes: id, secret (tuple), max_guesses
    # history: list of (guess tuple, Feedback), oldest first
    # properties: status, guesses_left
    def add_guess(self, guess) -> Feedback
```

- `add_guess` receives a tuple already validated by `parse_guess`.
- `won` when a guess equals the secret, including on the last turn.
- `lost` when `max_guesses` guesses have been made without a win.
- `guesses_left` is `max_guesses - len(history)`, also after a win.
- After `won` or `lost`, `add_guess` raises `GameFinished` and changes nothing.
- Sending the same guess twice is allowed and uses two turns.

## Tests and acceptance

`python3 -m unittest discover` passes, covering at least these scores:

| secret | guess | exact, partial |
|---|---|---|
| red blue green yellow | red blue green yellow | 4, 0 |
| red blue green yellow | yellow green blue red | 0, 4 |
| red red blue green | red blue red red | 1, 2 |
| red red red red | red blue blue blue | 1, 0 |
| red blue blue blue | blue red red red | 0, 2 |
| red red blue blue | blue blue red red | 0, 4 |
| red green blue yellow | purple purple purple purple | 0, 0 |

Also test: every `parse_guess` rule above, a win on the first and on the 8th guess, a loss after 8,
and guessing after the game has finished.
