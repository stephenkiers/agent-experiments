# Questions for milestone 1

Each question has a suggested default. "Use the defaults" is a fine answer.

1. How many guesses does a player get in a practice game?
   Suggested: 10.

2. Can the secret code use the same colour more than once (for example red, red, blue, green)?
   Suggested: yes.

3. May a guess use the same colour more than once? This applies even if the secret never repeats a colour.
   Suggested: yes.

4. If a player sends a guess they have already made in the same game, should it use up a guess?
   Suggested: yes, it is treated like any other guess.

5. When should the player be shown the secret code?
   Suggested: as soon as the game is over, whether they won or lost. Never while it is in progress.

6. Should colour names be accepted only exactly as written ("red"), or also with different capitals or extra spaces ("Red", " red ")?
   Suggested: only exactly as written. Anything else is an invalid guess and does not use up a guess.

7. How long should a game be kept? While the server is running, can old or abandoned games ever be removed?
   Suggested: keep every game until the server stops.
