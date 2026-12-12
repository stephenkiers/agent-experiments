# M1-01: Game rules and game state

## Context

Code Duel is a Mastermind-style code-breaking game for children aged 7 to 12 (`BRIEF.md`). Milestone 1 is practice mode: one player guesses a secret code picked by the computer (`M1.md`), served over HTTP (`CONTRACT-M1.md`). The overall design is in `PLAN-M1.md`.

This is the first of three tickets and there is no code yet. You build the pure game logic. M1-02 adds storage and the API on top of it, and M1-03 adds the HTTP server.

Constraints: Python 3.9 or later, standard library only. Keep the code easy to change. No I/O, HTTP or threading in this ticket.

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

class InvalidGuess(ValueError): ...      # str(exc) is shown to the child
Feedback = namedtuple("Feedback", "exact partial")

def new_secret() -> tuple: ...
def parse_guess(value: object) -> tuple: ...
def score(secret, guess) -> Feedback: ...
```

- `new_secret` picks 4 colours independently with `secrets.choice`. Colours **can repeat**.
- `parse_guess` accepts a list of exactly 4 strings, each a colour name in **any letter case**, and returns a tuple of lower-case names. Surrounding spaces are not trimmed (`" red "` is invalid). Repeated colours are valid.
- `parse_guess` raises `InvalidGuess` for anything else, including `None`, a string, a dict, or a list with non-string items. It must never raise another exception. Messages:
  - not a list, or not 4 items: `Pick exactly 4 colours.`
  - an item that is not a known colour: `Use only these colours: red, blue, green, yellow, orange, purple.`
- `score`: `exact` counts positions where the colours match. `partial` counts right colours in wrong places, and each secret peg and each guess peg counts at most once, exact matches first. One way: the sum over colours of `min(count in secret, count in guess)`, minus `exact`.

## `codeduel/game.py`

```python
class GameFinished(Exception): ...
Turn = namedtuple("Turn", "guess feedback")

class Game:
    def __init__(self, game_id: str, secret: tuple, max_guesses: int = MAX_GUESSES): ...
    # attributes: id, secret, max_guesses, turns (list of Turn, oldest first)
    # properties: status, guesses_left, finished
    def submit(self, raw_guess: object) -> Turn: ...
```

- `status` is `"in_progress"`, `"won"` or `"lost"`, derived from `turns`: won if the last turn has 4 exact, otherwise lost if no guesses are left, otherwise in progress. So a correct 8th guess is a win.
- `finished` is true when the status is not `"in_progress"`.
- `submit` first raises `GameFinished` if the game is over (even if the guess is also invalid). Then it calls `parse_guess`, scores, appends the turn and returns it.
- An invalid guess raises `InvalidGuess` and changes nothing, so the player keeps the turn.
- Sending the same guess again is allowed and uses a guess.

## Acceptance criteria

`python3 -m unittest`, run from the repository root, passes and covers at least:

| Secret | Guess | exact, partial |
|---|---|---|
| red blue green yellow | red blue green yellow | 4, 0 |
| red blue green yellow | yellow green blue red | 0, 4 |
| red blue green yellow | orange purple orange purple | 0, 0 |
| red blue green yellow | red red red red | 1, 0 |
| red red blue blue | blue blue red red | 0, 4 |
| red red blue green | red blue red red | 1, 2 |

- Mixed-case input is accepted and stored in lower case.
- Each kind of invalid input raises `InvalidGuess` and leaves `guesses_left` unchanged.
- Win on the first and on the 8th guess; loss after 8 wrong guesses; `submit` after either raises `GameFinished`.
