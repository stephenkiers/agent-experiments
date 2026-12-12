# Change 3: Giving up a duel

A child who has to leave can give up a duel instead of leaving the other child waiting.

## Contract
`POST /duels/{id}/forfeit` (needs a token, no body needed)

`200`: the duel state. The duel is now `"finished"`, `winner` is the other player, `draw` is
`false`, `turn` is `null`.

- Allowed while the duel is in `setup` or `in_progress`, whoever's turn it is.
- `409` if the duel is `waiting` or already `finished`.
- `404` for an unknown duel, `403` if the caller is not one of its players.
- Every duel state carries `"forfeitedBy": "<playerId>" | null`: the player who gave up, `null`
  otherwise.
- As for any finished duel, the state now carries `secrets`. After a forfeit it holds the secrets
  that had been set (both, one or none).
