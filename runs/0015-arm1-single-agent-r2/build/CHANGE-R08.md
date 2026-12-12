# Change 8: Private duels

Two friends want to play each other without a stranger joining from the lobby.

## Contract
`POST /duels` accepts an optional body field `"private": true | false` (default `false`).

- Every duel state carries `"private": <bool>` and `"code": "<string>" | null`.
- A private duel gets a `code`: 6 characters, upper-case letters and digits, different for every
  duel. A duel that is not private has `"code": null`.
- A private duel never appears in `GET /lobby`.
- `POST /duels/{id}/join` on a private duel: `403`.
- `POST /duels/join-by-code` (needs a token), body `{"code": "<code>"}`, letter case ignored.
  `200`: the duel state, now in `"setup"`, exactly as after a normal join.
  `404` if no duel has that code. `409` if that duel is not waiting or the caller is its host.
- `private` combines with `difficulty`.
