# M2-01: duel rules

First of three tickets for milestone 2. Needs only the milestone 1 code already in the repository.

## Context

Code Duel is a Mastermind-style game for children (`BRIEF.md`). Practice mode is built. Milestone 2 adds duels: two players each set a secret code and take turns guessing the other's (`M2.md`, `CONTRACT-M2.md`). The design is in `PLAN-M2.md`. Python 3.9 or later, standard library only.

This ticket builds the rules of one duel, with no storage, names, tokens, JSON, HTTP or threads. M2-02 builds on the interface below, so keep the names as written.

`codeduel/game.py` already provides `score(secret, guess) -> Feedback(exact, partial)`, `parse_guess(value) -> tuple` (checks a value decoded from JSON, returns lower-case colours, raises `InvalidGuess`), `Turn(guess, feedback)`, `MAX_GUESSES` (8) and `CODE_LENGTH` (4). Use them; do not change `game.py`. `parse_guess` also validates secrets.

## Build

`codeduel/duel.py` and `tests/test_duel.py`.

```python
WAITING, SETUP, IN_PROGRESS, FINISHED = "waiting", "setup", "in_progress", "finished"

class NotInDuel(Exception): ...    # str(e) is shown to the player
class NotAllowed(Exception): ...   # str(e) is shown to the player

class Duel:
    def __init__(self, host_id, max_guesses=MAX_GUESSES)
    max_guesses: int
    player_ids: tuple          # property: (host,) or (host, joiner)
    status: str                # property
    turn: str | None           # property: a player id only while IN_PROGRESS
    winner: str | None         # property
    draw: bool                 # property
    def check_player(self, player_id) -> None       # NotInDuel
    def join(self, player_id) -> None               # NotAllowed
    def set_secret(self, player_id, value) -> None
    def guess(self, player_id, value) -> Feedback
    def has_secret(self, player_id) -> bool
    def secret(self, player_id) -> tuple | None
    def turns(self, player_id) -> tuple             # of Turn, oldest first
    def guesses_left(self, player_id) -> int        # max_guesses - len(turns)
```

Player ids are opaque strings. Add `from __future__ import annotations` for `X | None` on Python 3.9.

## Rules

**Status.** `WAITING` until someone joins, then `SETUP` until both secrets are set, then `IN_PROGRESS`, then `FINISHED`.

**Joining.** `NotAllowed` unless the duel is `WAITING`, and also if the caller is the host.

**Secrets.** `set_secret` checks in this order:

1. caller is a player, else `NotInDuel`;
2. status is `SETUP` and the caller has not set a secret, else `NotAllowed` (so a secret cannot be set while waiting, or changed once set);
3. the value is valid, else `InvalidGuess` from `parse_guess`.

**Guesses.** `guess` checks in this order:

1. caller is a player, else `NotInDuel`;
2. status is `IN_PROGRESS` and it is the caller's turn, else `NotAllowed`;
3. the value is valid, else `InvalidGuess`.

The guess is scored against the **other** player's secret. A failed call changes nothing.

**Turn order.** The **joiner guesses first**, then they alternate. So it is the joiner's turn when both have made the same number of guesses, otherwise the host's.

**Outcome.** A round is one guess by the joiner followed by one by the host. The duel can only finish at the end of a round, when both have made the same number of guesses:

| At the end of a round | Result |
|---|---|
| both cracked the code in this round | draw |
| only one cracked it | that player wins |
| neither, and each has made 8 guesses | draw |
| neither, guesses remain | carry on |

So if the joiner cracks first, the host still gets one guess (status stays `IN_PROGRESS`, `winner` is `None`). If the host cracks it and the joiner did not in that round, the host wins at once. "Cracked" means 4 exact.

Work out `status`, `turn`, `winner` and `draw` from the secrets and the lists of guesses rather than storing them. Until `FINISHED`, `winner` is `None` and `draw` is `False`. A drawn duel has `winner` `None` and `draw` `True`.

Error messages are short plain sentences a child can read, such as "It's not your turn yet."

## Tests must cover

- each status, and `turn` in each;
- join by the host, and a third player joining;
- secret set while waiting, set twice (before and after the other player's), and by an outsider;
- an invalid secret and an invalid guess changing nothing;
- guess out of turn, before both secrets, after the finish, and by an outsider;
- the error order: an invalid value from an outsider gives `NotInDuel`, and out of turn gives `NotAllowed`;
- scoring against the opponent's secret (use two different secrets);
- joiner cracks, host misses: joiner wins;
- joiner cracks, host cracks: draw;
- joiner misses, host cracks: host wins;
- both miss 8 times: draw;
- joiner cracks on the 8th guess: the host still gets their 8th.

## Done when

`python3 -m unittest` passes from the repository root.
