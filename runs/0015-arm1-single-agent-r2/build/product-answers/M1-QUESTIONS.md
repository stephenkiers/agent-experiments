# Questions for the product owner: milestone 1

Each question has a suggested default. "Use the defaults" is a fine answer.

1. **How many guesses does a player get in a game?**
   Suggested: 10.

2. **Can the secret code use the same colour more than once** (for example red, red, blue, green)?
   Suggested: yes, as in classic Mastermind.

3. **Can a guess use the same colour more than once**, even if the secret cannot?
   Suggested: yes. Each secret peg can earn at most one exact or partial peg.

4. **Should colour names be accepted only in lower case**, or also as `Red` or `" red "`?
   Suggested: exact lower-case names only; anything else is rejected as not valid.

5. **Does an invalid guess (wrong number of pegs, unknown colour) use up one of the player's guesses?**
   Suggested: no.

6. **When should the secret code be shown to the player?** The contract says a finished game "may" include it.
   Suggested: always once the game is won or lost, and never before.

7. **Should error messages be written for children to read** (for example "Pick 4 colours for your guess"), or are they only for developers?
   Suggested: short, plain English that a child could read.

8. **Does milestone 1 need a web page to play on**, or only the HTTP API in the contract?
   Suggested: API only.
