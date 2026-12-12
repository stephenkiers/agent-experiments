# Code Duel

    PORT=8000 ./run.sh                 # start the server
    python3 -m unittest discover       # run the tests

Saved data goes in `$DATA_DIR`, or `data/` beside `run.sh`. Run one server per
data folder.

- `codeduel/rules.py`: colours, limits, checking and scoring guesses
- `codeduel/games.py`: practice game state and its store
- `codeduel/players.py`: guests, accounts and tokens
- `codeduel/passwords.py`: password rules and hashing
- `codeduel/duels.py`: duel rules, state and its store
- `codeduel/leaderboard.py`: ranking players by duels won
- `codeduel/storage.py`: saving to disk (SQLite)
- `codeduel/changes.py`: saving several stores' changes together
- `codeduel/api.py`: routes and status codes
- `codeduel/server.py`: HTTP

## Difficulty

`normal` is 4 pegs, 6 colours and 8 guesses; `hard` is 5 pegs, 8 colours (adds
pink and white) and 10 guesses. The limits are in `codeduel/rules.py`.

## Practice games

A game started with a token belongs to that player: only they can read, guess or
ask for a hint, and `GET /me/games` lists their games. A game started without an
`Authorization` header is anonymous and open to anyone.

## Hints

`POST /games/{id}/hint` reveals one peg of a practice game, picked at random
from those not hinted yet. It costs a guess: at most 2 per game, and never the
last guess. Duels have no hints.

## Accounts

- Usernames ignore capitals, and are shown as typed at sign-up.
- Passwords need at least 4 characters. Only salted hashes are stored.
- Logins never run out, and logging in again keeps earlier logins working.
- `POST /logout` ends only the token it is called with, for guests too. A guest
  cannot log in again.
- There is no limit on wrong password tries.
- A guest may use the same name as an account's username.

## Deleting an account

`POST /me/delete` with the account's password removes the account, its logins
and its practice games, and frees the username. Waiting duels go, duels under
way are forfeited, and finished ones show the name as "deleted player". Nobody
can ask for a rematch against a deleted player (`409`). Guests cannot delete.

## Statistics

`GET /players/{playerId}/stats` counts a player's finished duels as won, lost
or drawn. Practice games do not count. Any signed-in player may ask about any
player.

## Leaderboard

`GET /leaderboard` (no sign-in needed) lists up to 10 players with an account
who have won a duel: most wins, then fewest losses, then name. Guests are never
listed.

## Private duels

`POST /duels` with `"private": true` makes a duel that stays out of the lobby.
The host gives its 6-character code to a friend, who joins with
`POST /duels/join-by-code`. A rematch of a private duel is private too, with a
new code. There is no limit on wrong code tries.

## Duel rules

- The child who joined guesses first. Each child has 8 guesses (10 in hard).
- If the first guesser cracks the code, the host still gets their guess in that
  round. If both crack it, or neither does with all their guesses, it is a draw.
- A secret cannot be changed once set.
- Names are trimmed of surrounding spaces and need not be unique.
- A child may be in several duels at once. Duels never expire.
- Either child may give up with `POST /duels/{id}/forfeit` once someone has
  joined, on any turn. The other child wins.
- Once a duel is finished either child may ask for a rematch with
  `POST /duels/{id}/rematch`. The roles swap, so the other child guesses first.
