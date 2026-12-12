# Code Duel

A code-breaking game for children. Python 3.9 or later, standard library only.

## Run

```sh
PORT=8000 ./run.sh
```

## Test

```sh
python3 -m unittest
```

## Example

With the server running, start a game:

```sh
curl -X POST http://localhost:8000/games
```

Two children can also play a duel. Create a player, then open a duel with the
`token` from the reply:

```sh
curl -X POST http://localhost:8000/players -d '{"name": "Sam"}'
curl -X POST http://localhost:8000/duels -H 'Authorization: Bearer <token>'
```

Practice routes are described in `CONTRACT-M1.md`, duel routes in
`CONTRACT-M2.md`.
