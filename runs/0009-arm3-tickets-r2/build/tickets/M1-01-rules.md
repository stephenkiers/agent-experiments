# M1-01: game rules

## Context

Code Duel is a Mastermind-style code-breaking game for children (see `BRIEF.md`). Milestone 1 is a
single-player practice mode served over HTTP (`PLAN-M1.md`). This ticket is the first of three: the
pure game rules. No HTTP and no game state.

Python 3.9 or later, standard library only.

## Build

`codeduel/__init__.py` (empty), `codeduel/rules.py`, `tests/__init__.py` (empty),
`tests/test_rules.py`, and a `.gitignore` containing `__pycache__/`.

`codeduel/rules.py` provides exactly these names, which later tickets use:

```python
COLOURS = ("red", "blue", "green", "yellow", "orange", "purple")
CODE_LENGTH = 4
MAX_GUESSES = 8

class InvalidGuess(ValueError): ...   # str(error) is a message fit to return to a client

class Feedback(NamedTuple):
    exact: int
    partial: int

def make_secret() -> tuple: ...
def parse_guess(value) -> tuple: ...
def score(secret, guess) -> Feedback: ...
```

### `make_secret`

Returns `CODE_LENGTH` colours, each chosen independently with `secrets.choice`, so colours can
repeat.

### `parse_guess`

`value` is whatever came out of the JSON request, so it can be any type.

- Valid: a list of exactly 4 strings, each a colour name in any letter case. Returns a tuple of the
  lower-case names.
- Anything else raises `InvalidGuess`: not a list (including `None` or a string), wrong length, a
  non-string item, or an unknown colour. Do not strip spaces: `" red "` is invalid.
- Repeated colours are valid.
- Messages are short plain English, for example `guess must be a list of 4 colours` or
  `unknown colour: pink`.

### `score`

Takes two valid lower-case sequences of length 4.

- `exact`: positions where guess and secret have the same colour.
- `partial`: right colour in the wrong place. Each secret peg and each guess peg counts at most
  once, and exact matches are used up first. One way: for each colour take the smaller of its count
  in the secret and in the guess, add these up, and subtract `exact`.

## Tests

`score` (R, B, G, Y, O, P are the colours in the order above):

| secret | guess | exact | partial |
| --- | --- | --- | --- |
| R B G Y | R B G Y | 4 | 0 |
| R B G Y | Y G B R | 0 | 4 |
| R B G Y | O O P P | 0 | 0 |
| R B G Y | R R R R | 1 | 0 |
| R R B B | B B R R | 0 | 4 |
| R R B G | R B R R | 1 | 2 |
| R B G Y | O R R O | 0 | 1 |

`parse_guess`: a lower-case list, a mixed-case list (`"Red"`, `"BLUE"`), repeated colours, and each
invalid case above.

`make_secret`: length 4 and every item in `COLOURS`.

## Done when

`python3 -m unittest discover -s tests -t .` passes from the repository root.
