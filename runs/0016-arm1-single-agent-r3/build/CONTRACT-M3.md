# HTTP contract, milestone 3

Everything in `CONTRACT-M1.md` and `CONTRACT-M2.md` still holds. All bodies are JSON. Error bodies
are `{"error": "<message>"}`.

## Saved data
The server keeps its saved data in the folder named by the `DATA_DIR` environment variable. If
`DATA_DIR` is not set, it uses a folder named `data` beside `run.sh`. The folder may not exist yet.

The server process may be killed at any moment without warning and started again with the same
`DATA_DIR`. After a restart every account can log in, and every duel is exactly as it was when the
last response was sent: same id, players, secrets, guesses, turn and status.

Passwords must not be stored in plain text.

## POST /accounts
Body: `{"username": "<3 to 20 letters, digits or _>", "password": "<string>"}`

`201`: `{"playerId": "<string>", "token": "<string>", "name": "<string>"}`. The account is a player
like any other: the token works on every endpoint that needs one.
`400` if the username or the password is not acceptable. `409` if the username is taken.

## POST /login
Body: `{"username": "<string>", "password": "<string>"}`

`200`: `{"playerId": "<string>", "token": "<string>", "name": "<string>"}`. The `playerId` is the
same every time the account logs in.
`401` for an unknown username or a wrong password.

## GET /me
Needs a token. `200`: `{"playerId": "<string>", "name": "<string>", "account": <bool>}`.
`account` is `true` for a player with an account and `false` for a guest.

## GET /me/duels
Needs a token. `200`: `{"duels": [<duel state>, ...]}`: every duel the caller is a player in,
oldest first, each in the form `GET /duels/{id}` gives.

## Guests
`POST /players` works as before.
