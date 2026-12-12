# Change 1: Hard mode

Older children find the game too easy. Add a harder version.

## Contract
`POST /games` and `POST /duels` accept an optional body field `"difficulty"`: `"normal"` (the
default when the field is missing) or `"hard"`. Any other value: `400`.

A hard game or duel uses **5 pegs**, **8 colours** (the six existing ones plus `pink` and `white`)
and **10 guesses** (per player in a duel). Everything else works as in normal mode: secrets, guesses,
feedback, letter case, invalid input, turns, wins and draws.

- In a hard game the server's secret is 5 pegs drawn from the 8 colours.
- A code or guess of the wrong length for its game or duel is not valid (`400`).
- `pink` and `white` are not valid in a normal game or duel.
- Game states and duel states carry `"difficulty": "normal" | "hard"`. `maxGuesses` is 10 in hard.
- Each entry in `GET /lobby` carries `"difficulty"` too.
