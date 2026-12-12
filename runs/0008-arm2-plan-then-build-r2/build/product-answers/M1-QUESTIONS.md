# Milestone 1: product questions

Each question has a suggested default. "Defaults are fine" is a complete answer.

1. **How many guesses does a player get?** Suggested: 10.

2. **Can the secret code repeat a colour** (for example red, red, blue, green)? Suggested: yes.

3. **Can a guess repeat a colour, even if the secret cannot?** Suggested: yes.

4. **Does an invalid guess use up one of the player's guesses?** Invalid means, for example, the wrong number of pegs or an unknown colour. Suggested: no.

5. **Should colour names be forgiving?** For example, should `"Red"` or `" red "` count as `red`, or be rejected as invalid? Suggested: reject them; only the six lowercase names are valid.

6. **When should the secret code be shown?** Suggested: always once the game is won or lost, never while it is in progress.

7. **Will children see the error messages?** If so, they should be written in plain, friendly English. Suggested: yes, write them that way.

8. **Does milestone 1 need a page that children can play in a browser, or only the HTTP server in the contract?** Suggested: only the HTTP server.

9. **May the server forget old games?** Suggested: no, keep every game until the server restarts.
