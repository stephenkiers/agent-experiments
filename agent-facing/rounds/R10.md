# Change 10: Deleting an account

Parents can ask for their child's account to be removed.

## Contract
`POST /me/delete` (needs a token), body `{"password": "<the account's password>"}`

`200`: `{"ok": true}`. `403` for a wrong or missing password (nothing changes). `409` if the caller
is a guest. `401` without a valid token.

After a successful delete:
- Every token of the account stops working (`401`), and logging in with the old username and
  password gives `401`.
- The username is free again. Signing up with it creates a new player with a new `playerId`.
- Duels of the deleted player that were `waiting` are removed: `404` from then on, gone from the
  lobby.
- Duels of the deleted player in `setup` or `in_progress` end as a forfeit by the deleted player:
  the other player wins and `forfeitedBy` is the deleted player's id.
- Finished duels stay. In every duel state the deleted player keeps their `playerId`, and their
  `name` reads `"deleted player"`.
- The deleted player is not on the leaderboard, and `GET /players/{id}/stats` for them gives `404`.
- The other player's statistics still count their duels against the deleted player.
