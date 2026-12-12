# HTTP contract, milestone 2

Everything in `CONTRACT-M1.md` still holds. All bodies are JSON. Error bodies are
`{"error": "<message>"}`. Codes and guesses use the same 4 pegs and 6 colours as practice mode.

## POST /players
Body: `{"name": "<1 to 20 characters>"}`

`201`: `{"playerId": "<string>", "token": "<string>", "name": "<string>"}`
`400` for a missing or empty name.

Every endpoint below needs the header `Authorization: Bearer <token>`. `401` if it is missing or
not a known token.

## POST /duels
Opens a duel. The caller is the host.
`201`: a duel state (see below) with `"status": "waiting"`.

## GET /lobby
`200`: `{"duels": [{"id": "<string>", "host": {"playerId": "<string>", "name": "<string>"}}]}`
Lists duels that are waiting for a second player, and only those.

## POST /duels/{id}/join
`200`: the duel state, now with `"status": "setup"`.
`409` if the duel is not waiting, or the caller is its host.

## POST /duels/{id}/secret
Body: `{"secret": ["red", "blue", "green", "yellow"]}`
`200`: the duel state. When both secrets are set the status becomes `"in_progress"`.
`400` for a code that is not valid. `409` when a secret may not be set.

## POST /duels/{id}/guesses
Body: `{"guess": ["red", "blue", "green", "yellow"]}`. The guess is scored against the other
player's secret.

`200`:
```json
{"feedback": {"exact": <int>, "partial": <int>}, "status": "in_progress" | "finished",
 "turn": "<playerId>" | null, "guessesLeft": <int>}
```
`guessesLeft` is the caller's own. `400` for a guess that is not valid. `409` if the duel is not in
progress or it is not the caller's turn.

## GET /duels/{id}
`200`, the duel state:
```json
{"id": "<string>", "status": "waiting" | "setup" | "in_progress" | "finished",
 "players": [{"playerId": "<string>", "name": "<string>", "secretSet": <bool>,
              "guesses": [{"guess": [<colour>, ...], "feedback": {"exact": <int>, "partial": <int>}}]}],
 "turn": "<playerId>" | null, "winner": "<playerId>" | null, "draw": <bool>, "maxGuesses": <int>}
```
The host is first in `players`. Both players see each other's guesses and feedback.
When the duel is finished the state also carries `"secrets": {"<playerId>": [<colour>, ...]}` for
both players. **No response may reveal any secret before the duel is finished.**

## Errors common to all duel endpoints
`404` for an unknown duel. `403` if the caller is not one of the duel's players (joining excepted).
