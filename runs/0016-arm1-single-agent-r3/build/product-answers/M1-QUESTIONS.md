# Milestone 1 questions

Each has a suggested default. "Use the defaults" is a fine answer.

1. How many guesses does a player get in a game?
   Suggested: 10.

2. Can the secret code use the same colour more than once (for example red, red, blue, green)?
   Suggested: yes.

3. May a guess repeat a colour, even if the secret cannot?
   Suggested: yes.

4. Should colour names be accepted only exactly as written (`"red"`), or also with different capitals or extra spaces (`"Red"`, `" red "`)?
   Suggested: exactly as written; anything else is an invalid guess.

5. An invalid guess (wrong number of pegs, unknown colour) gets an error. Should it leave the number of guesses left unchanged?
   Suggested: yes, it costs nothing.

6. When a game is won or lost, should the secret code be shown to the player? The contract says it "may" be.
   Suggested: yes, show it for both won and lost games, and never while the game is in progress.

7. Error messages may be shown to children. Should they be written in plain, child-friendly English (for example "Pick 4 colours.")?
   Suggested: yes.
