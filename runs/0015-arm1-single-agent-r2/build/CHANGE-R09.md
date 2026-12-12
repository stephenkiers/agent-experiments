# Change 9: Practice games that belong to a player

Until now anyone who knows a practice game's id can play it. Logged-in children get their own.

## Contract
- `POST /games` **with** a valid token: the game belongs to that player. With an `Authorization`
  header that is not a valid token: `401`. With no `Authorization` header: an anonymous game, as
  before.
- Every game state carries `"owner": "<playerId>" | null` (`null` for an anonymous game).
- A game that has an owner can only be read or played by its owner. This covers
  `GET /games/{id}`, `POST /games/{id}/guesses` and `POST /games/{id}/hint`: `401` without a valid
  token, `403` for a valid token of another player.
- Anonymous games work for everyone, with or without a token, as before.
- `GET /me/games` (needs a token): `200` `{"games": [<game state>, ...]}`, the caller's own games,
  oldest first. Anonymous games are never listed.
- Guests and accounts are treated the same.
