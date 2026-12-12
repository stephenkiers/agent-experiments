# M1-01: game rules

First of three tickets. Nothing comes before it.

## Context

Code Duel is a Mastermind-style game for children (`BRIEF.md`). Milestone 1 is practice mode: one player against the computer, over HTTP (`M1.md`, `CONTRACT-M1.md`). The overall design is in `PLAN-M1.md`. Python 3.9 or later, standard library only.

This ticket builds the rules with no HTTP, ids or storage. M1-02 builds on the interface below, so keep the names as written.

## Build

`codeduel/__init__.py` (empty), `codeduel/game.py`, `tests/__init__.py` (empty), `tests/test_game.py`, and a `.gitignore` that covers `__pycache__/`.

```python
COLOURS = ("red", "blue", "green", "yellow", "orange", "purple")
CODE_LENGTH = 4
MAX_GUESSES = 8
IN_PROGRESS, WON, LOST = "in_progress", "won", "lost"

class InvalidGuess(ValueError): ...   # str(e) is the message shown to the player
class GameOver(Exception): ...        # str(e) is the message shown to the player

@dataclass(frozen=True)
class Feedback:
    exact: int
    partial: int

@dataclass(frozen=True)
class Turn:
    guess: tuple      # lower-case colour names
    feedback: Feedback

def score(secret, guess) -> Feedback
def parse_guess(value) -> tuple       # value is anything decoded from JSON
def random_secret() -> tuple          # use the `secrets` module

class Game:
    def __init__(self, secret, max_guesses=MAX_GUESSES)
    secret: tuple
    max_guesses: int
    turns: list       # of Turn, oldest first
    status: str       # property: IN_PROGRESS, WON or LOST
    guesses_left: int # property: max_guesses - len(turns)
    def guess(self, value) -> Feedback
```

## Rules

- `exact` counts pegs with the right colour in the right place.
- `partial` counts right colours in the wrong place. Each peg is counted at most once. `exact + partial` equals the sum, over colours, of the smaller of the count in the secret and the count in the guess.
- Secrets and guesses may repeat colours.
- `parse_guess` accepts only a list of exactly 4 strings, each a colour name in any letter case, and returns them in lower case. Do not trim spaces: `" red"` is invalid. Anything else raises `InvalidGuess`, including `None`, a string, a dict, or a list holding numbers or lists.
- Messages are short plain sentences for children, such as "Pick exactly 4 colours." or "Use only red, blue, green, yellow, orange or purple."
- `Game.guess` first raises `GameOver` if the game is won or lost, even when the value is also invalid. Then it parses, scores and records the turn. An invalid guess changes nothing.
- 4 exact means `WON`, including on the 8th guess. An 8th guess that is not correct means `LOST`.
- Repeating an earlier guess is allowed and uses a turn.

## Tests must cover

Scoring (secret, guess, exact, partial):

| Secret | Guess | E | P |
|---|---|---|---|
| red blue green yellow | red blue green yellow | 4 | 0 |
| red blue green yellow | yellow green blue red | 0 | 4 |
| red blue green yellow | red red red red | 1 | 0 |
| red blue green yellow | purple purple purple purple | 0 | 0 |
| red red blue green | red blue red red | 1 | 2 |
| red red blue blue | blue blue red red | 0 | 4 |
| red blue blue blue | blue red red red | 0 | 2 |

Also: mixed-case input; each kind of invalid input, with no turn used; win early; win on the 8th guess; loss after 8; `GameOver` after a win and after a loss; `random_secret` returns 4 valid colours.

## Done when

`python3 -m unittest` passes from the repository root.
