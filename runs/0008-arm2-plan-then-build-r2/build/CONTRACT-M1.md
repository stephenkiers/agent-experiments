# HTTP contract, milestone 1

All request and response bodies are JSON.

## GET /health
`200` with any JSON body.

## POST /games
Starts a practice game. Body may be empty or `{}`.

`201`:
```json
{"id": "<string>", "status": "in_progress", "maxGuesses": <int>, "guessesLeft": <int>, "guesses": []}
```

## POST /games/{id}/guesses
Body: `{"guess": ["red", "blue", "green", "yellow"]}`

`200`:
```json
{"feedback": {"exact": <int>, "partial": <int>}, "status": "in_progress" | "won" | "lost", "guessesLeft": <int>}
```
When the game is finished the response may also carry `"secret": [<colour>, ...]`.

Errors: `400` for a guess that is not valid, `404` for an unknown game, `409` for a guess on a
finished game. Error bodies are `{"error": "<message>"}`.

## GET /games/{id}
`200`:
```json
{"id": "<string>", "status": "...", "maxGuesses": <int>, "guessesLeft": <int>,
 "guesses": [{"guess": [<colour>, ...], "feedback": {"exact": <int>, "partial": <int>}}]}
```
When the game is finished the response may also carry `"secret"`. `404` for an unknown game.
