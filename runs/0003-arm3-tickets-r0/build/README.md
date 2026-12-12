# Code Duel

A code-breaking game for children, based on Mastermind. Needs Python 3.9 or
later and nothing else.

## Run

    PORT=8000 ./run.sh

Then, for example:

    curl -i http://127.0.0.1:8000/health
    curl -i -X POST http://127.0.0.1:8000/games

## Duels

Two children can play against each other, each on their own device. Pick a name
to get a token, then send it in the `Authorization` header:

    curl -i -X POST http://127.0.0.1:8000/players -d '{"name": "Sam"}'
    curl -i -X POST http://127.0.0.1:8000/duels -H "Authorization: Bearer <token>"
    curl -i http://127.0.0.1:8000/lobby -H "Authorization: Bearer <token>"

The HTTP interface is described in `CONTRACT-M1.md` (practice) and
`CONTRACT-M2.md` (duels). Players, games and duels are kept in memory and are
lost when the server stops.

## Test

    python3 -m unittest

The server tests open a port on `127.0.0.1`.
