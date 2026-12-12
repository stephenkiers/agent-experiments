# Change 6: Leaderboard

A leaderboard for the home screen.

## Contract
`GET /leaderboard` (no token needed)

`200`: `{"leaders": [{"playerId": "<string>", "name": "<string>", "won": <int>, "lost": <int>,
"drawn": <int>}, ...]}`

- Only players **with an account** who have won at least one duel are listed. Guests never are.
- Order: most `won` first; then fewest `lost`; then `name` in alphabetical order, ignoring letter
  case.
- At most 10 entries.
- Counts follow the same rules as the player statistics.
