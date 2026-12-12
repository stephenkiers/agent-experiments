# Code Duel

A code-breaking game for children, served over HTTP.
Needs Python 3.9 or later; no third-party packages.

## Run

    PORT=8000 ./run.sh

Devices on the same network connect to the server machine's address and `PORT`.

## Practice

One child cracks a random code (see `CONTRACT-M1.md`).

## Duels

Two children each pick a name, then one opens a duel and the other joins it from
the lobby. Each sets a secret code and they take turns guessing the other's,
with the player who joined going first (see `CONTRACT-M2.md`).

## Test

    python3 -m unittest discover

Games, players and duels are kept in memory, so they are lost when the server restarts.
