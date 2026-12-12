# Code Duel

A code-breaking game for children. Python 3, standard library only.

## Run

    PORT=8000 ./run.sh

The HTTP interface is described in `CONTRACT-M1.md` (practice) and
`CONTRACT-M2.md` (duels). Games, players and duels are kept in memory and are
lost when the server stops.

## Duels

Two children on the same network play against each other:

1. Each picks a name with `POST /players` and gets a token. Send it on every
   duel request as `Authorization: Bearer <token>`.
2. One opens a duel (`POST /duels`). The other finds it (`GET /lobby`) and
   joins (`POST /duels/{id}/join`).
3. Each sets a secret code (`POST /duels/{id}/secret`). It cannot be changed.
4. They take turns (`POST /duels/{id}/guesses`), the player who joined first.
   `GET /duels/{id}` shows whose turn it is.

Each player has 8 guesses. If the player who joined cracks the code, the host
still gets one more guess, and cracking it too makes a draw. If only the host
cracks it, the host wins. If nobody does, it is a draw.

## Test

    python3 -m unittest

`tests/test_server.py` needs permission to listen on a local port.
