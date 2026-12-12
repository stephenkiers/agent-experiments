# Change 2: Hints in practice mode

A stuck child can ask for a hint in a practice game. A hint costs a guess.

## Contract
`POST /games/{id}/hint` (no body needed)

`200`: `{"position": <int>, "colour": "<colour>", "guessesLeft": <int>, "status": "in_progress"}`
`position` counts from 0. `colour` is the secret's colour at that position.

- A hint uses up one guess: `guessesLeft` goes down by one. It is not added to `guesses`.
- At most 2 hints per game. The second hint is for a different position than the first.
- `409` if the game already had 2 hints, if the game is finished, or if only one guess is left.
  A refused hint costs nothing.
- `404` for an unknown game.
- The game state carries `"hints": [{"position": <int>, "colour": "<colour>"}, ...]` in the order
  given, `[]` at the start.
- Hints work the same in normal and hard games. Duels have no hints.
