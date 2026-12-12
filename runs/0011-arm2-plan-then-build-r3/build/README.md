# Code Duel

A code-breaking game for children. Practice mode is described in `CONTRACT-M1.md`, duels between
two children in `CONTRACT-M2.md`.
Python 3 standard library only.

## Run

    PORT=8000 ./run.sh

`PORT` defaults to 8000. Games, players and duels are kept in memory and are lost when the server stops.

## Test

    python3 -m unittest
