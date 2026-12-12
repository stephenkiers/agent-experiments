# Change 4: Rematch

After a duel, the two children can play again without going through the lobby.

## Contract
`POST /duels/{id}/rematch` (needs a token, no body needed). Either player of a finished duel may
call it.

- `201`: the state of a **new** duel with the same two players, already in `"setup"`, with the same
  difficulty. The roles swap: the joiner of the old duel is the host of the new one (first in
  `players`). The new duel never appears in the lobby.
- If a rematch of this duel was already made (by either player): `200` with the state of that same
  new duel. One duel has at most one rematch. The new duel can itself be rematched once finished.
- `409` if the duel is not finished. `404` unknown duel, `403` not one of its players.
- Every duel state carries `"rematchId": "<duel id>" | null`: the id of its rematch, `null` if none.
