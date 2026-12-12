# Questions for the product owner: milestone 1

Each question has a suggested answer. "Yes to the suggestion" is enough.

1. **How many guesses does a player get?**
   Suggestion: 10.

2. **Can a colour appear more than once in the secret code?** For example, `red, red, blue, green`.
   Suggestion: yes, each peg is picked independently from the 6 colours.

3. **Can a player repeat a colour in a guess?**
   Suggestion: yes, even if question 2 is answered "no".

4. **Does an invalid guess (wrong number of pegs, unknown colour) use up one of the player's guesses?**
   Suggestion: no.

5. **Should colour names be accepted in other forms, such as `"Red"`, `"RED"` or `" red "`?**
   Suggestion: no, only the six lower-case names exactly. The others count as invalid guesses.

6. **When is the secret code shown to the player?**
   Suggestion: as soon as the game is finished, whether it was won or lost, and never before.

7. **If a player sends the same guess a second time in one game, what happens?**
   Suggestion: it is treated like any other guess and uses up one guess.

8. **Do old or abandoned games ever need to be removed, or can they stay until the server restarts?**
   Suggestion: they stay until the server restarts.

9. **Who reads the error messages: the child, or only the developer of the screen the child uses?**
   Suggestion: the developer, so short plain-English messages that say what was wrong are enough.
