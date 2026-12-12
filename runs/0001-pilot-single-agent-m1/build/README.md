# Code Duel

Milestone 1: practice mode. Python 3, standard library only.

    PORT=8000 ./run.sh
    python3 -m unittest

- `codeduel/rules.py`: colours, code length, guess limit, scoring
- `codeduel/game.py`: game state, when the secret is revealed, in-memory store
- `codeduel/server.py`: HTTP routes and error codes

Games are held in memory and are lost when the server stops.
