# Questions for the product owner: milestone 1

Each question has a suggested answer. "Yes to all suggestions" is a fine reply.

1. **Number of guesses.** How many guesses does a player get in a practice game?
   *Suggestion: 10.*

2. **Repeated colours in the secret.** Can the computer's code use a colour more than once, such as red, red, blue, green?
   *Suggestion: yes, as in classic Mastermind.*

3. **Repeated colours in a guess.** Can a player's guess use a colour more than once?
   *Suggestion: yes, even if the answer to question 2 is no.*

4. **Showing the secret.** When should the player be shown the secret code?
   *Suggestion: once the game is over, whether won or lost, and never before.*

5. **Invalid guesses.** If a guess has the wrong number of pegs or an unknown colour, does it use up one of the player's guesses?
   *Suggestion: no. The player sees an error and tries again.*

6. **Same guess twice.** If a player repeats an earlier guess, what happens?
   *Suggestion: it is accepted and uses up a guess like any other.*

7. **Spelling of colours.** Should `"Red"`, `"RED"` or `" red "` be accepted as `red`?
   *Suggestion: no. Only the exact lowercase names are valid.*

8. **Error messages.** Will children read the error messages, so that they should be written in simple, friendly language?
   *Suggestion: yes, short plain sentences such as "Pick exactly 4 colours."*

9. **Choices at the start of a game.** Can the player choose anything, such as difficulty, code length or number of guesses? If a request to start a game includes settings anyway, should they be ignored or refused?
   *Suggestion: no choices in milestone 1, and any settings sent are ignored.*

10. **Keeping old games.** Must every game stay available for as long as the server is running, including finished and abandoned ones? Losing all games when the server restarts is already allowed.
    *Suggestion: yes, keep them all until restart.*

11. **Screen for children.** Is milestone 1 only the server described in the contract, or do you also expect a web page to play on?
    *Suggestion: server only.*
