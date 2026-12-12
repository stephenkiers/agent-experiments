# Plan: milestone 2, duels

Sources: `BRIEF.md`, `M2.md`, `CONTRACT-M2.md`, `QUESTIONS.md`, `ANSWERS.md`.

## Product rules

| Rule | Value | Source |
|---|---|---|
| Guesses per player | 8 | answers 1, 4 |
| First guess | the player who joined, not the host | answer 2 |
| Cracking a code | the round is finished first. A round is one guess by the joiner, then one by the host. If both crack in it, a draw; if one does, that player wins | answer 3 |
| Nobody cracks | draw after 8 guesses each | answers 1, 4 |
| Secret | locked once set | answer 5 |

Answers 6 to 10 were left to us. We decide:

- A player may be in any number of duels at once.
- Duels and players never expire. They last until the server stops.
- Two players may have the same name.
- Spaces at both ends of a name are removed, then it must be 1 to 20 characters.
- Line breaks and other invisible control characters are refused in names. Accents and emoji are allowed. There is no rude-word filter.

Where the contract is silent, we also decide:

- A secret can only be set in `setup`. Setting one while `waiting` is 409.
- Secrets and guesses may repeat colours and are accepted in any letter case, as in practice mode.
- An invalid secret or guess changes nothing, so the turn is kept.
- The lobby is oldest first and includes the caller's own waiting duels (joining one is 409).
- The guess response has exactly the four keys in the contract. Secrets appear only in the duel state.

## Design

```
codeduel/
  game.py           unchanged: colours, validation, scoring, MAX_GUESSES
  registry.py       unchanged: practice games
  duel.py           NEW  rules of one duel: joining, secrets, turns, outcome
  players.py        NEW  names, player ids, tokens
  duel_registry.py  NEW  all duels, locking, what may be shown
  api.py            practice routes; two small helpers made public
  duel_api.py       NEW  duel routes, bearer token, JSON shapes
  server.py         wires in duel_api and the two new stores
```

```
server ─┬─> duel_api ─┬─> players
        │             └─> duel_registry ──> duel ──> game
        └─> api ──> registry ──> game
```

For each request `server` calls `duel_api.handle` first. It returns `None` for anything that is not a duel route, and `server` then calls `api.handle` as it does today.

| Module | Interface | Knows nothing about |
|---|---|---|
| `duel` | `Duel.join/set_secret/guess`, derived `status/turn/winner/draw`; `NotInDuel`, `NotAllowed` | names, tokens, duel ids, JSON, threads |
| `players` | `PlayerRegistry.create/authenticate`, `Player`, `InvalidName` | duels, HTTP |
| `duel_registry` | `DuelRegistry.create/lobby/join/get/set_secret/guess`, returning frozen snapshots; `UnknownDuel` | tokens, JSON, HTTP |
| `duel_api` | `handle(players, duels, method, path, body, authorization)` | sockets, game rules |

### Key decisions

- **Practice mode is left alone.** Its registry and routes keep their behaviour and its tests are not edited.
- **Turn and outcome are derived** from the two lists of guesses. No stored turn or winner can drift out of step.
- **Secret visibility lives in one place.** `DuelState.secrets` is `None` until the duel is finished. `duel_api` can only send what the snapshot holds.
- **Tokens stay in `players`.** `Player` holds only id and name, so a duel cannot leak a token.
- **Players are separate from duels**, so accounts can later replace session identities in one module.
- **Concurrency.** `DuelRegistry` holds one lock around every read and change, so two joins cannot both succeed and a snapshot is never half updated. `PlayerRegistry` has its own lock.
- **Error order:** 401, then 404, 403, 409, 400. A bad body never hides the earlier errors.

## Steps

| Order | Ticket | Delivers | Done when |
|---|---|---|---|
| 1 | `tickets/M2-01-duel-rules.md` | `duel.py` | joining, secrets, turns and every outcome are tested |
| 2 | `tickets/M2-02-players-and-duel-registry.md` | `players.py`, `duel_registry.py` | snapshots hide secrets; simultaneous requests are safe |
| 3 | `tickets/M2-03-duel-http.md` | `duel_api.py`, server wiring, README | the M2 contract is met over real HTTP, and M1 tests still pass |

All tests run from the repository root with `python3 -m unittest`.
