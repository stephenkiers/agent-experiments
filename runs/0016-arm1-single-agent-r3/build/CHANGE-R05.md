# Change 5: Player statistics

Children want to see how they are doing.

## Contract
`GET /players/{playerId}/stats` (needs a token; any player may read any player's statistics)

`200`: `{"playerId": "<string>", "name": "<string>", "played": <int>, "won": <int>, "lost": <int>,
"drawn": <int>}`

- Only **finished** duels count. `played` = `won` + `lost` + `drawn`.
- A duel that ended by forfeit is a win for one player and a loss for the one who gave up.
- Practice games do not count.
- `404` for an unknown player. `401` without a valid token.
