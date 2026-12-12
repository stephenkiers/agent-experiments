# Questions for milestone 1

Each question has a suggested answer. "Yes to all suggestions" is a complete reply.

1. How many guesses does a player get per game?
   Suggestion: 10.

2. Can the secret code use the same colour more than once (for example red, red, blue, green)?
   Suggestion: yes, as in classic Mastermind.

3. Can a guess use the same colour more than once, even if the secret has no repeats?
   Suggestion: yes. Each secret peg earns at most one feedback peg.

4. How strict should we be about how colours are written? For example, is `"Red"` or `" red "` accepted as `red`?
   Suggestion: accept only the exact lowercase names. Anything else is rejected as an invalid guess.

5. Does an invalid guess (wrong number of pegs or unknown colour) use up one of the player's guesses?
   Suggestion: no.

6. When is the secret code shown to the player?
   Suggestion: once the game is won or lost, and never before.
