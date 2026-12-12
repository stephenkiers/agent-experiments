# Product questions for milestone 1

Each question has a suggested default. "Defaults are fine" is a complete answer.

1. **Number of guesses:** How many guesses does a player get in a game?
   Suggested: 10.

2. **Repeated colours in the secret:** Can the secret use a colour more than once (for example red, red, blue, green)?
   Suggested: yes, as in classic Mastermind.

3. **Repeated colours in a guess:** Can a guess use a colour more than once, even if the secret cannot?
   Suggested: yes. Each secret peg earns at most one feedback peg, exact matches first. For example, with secret red, blue, green, yellow, the guess red, red, red, red gets 1 exact and 0 partial.

4. **Repeating an earlier guess:** If a player sends exactly the same guess again, does it use up a guess, or is it rejected?
   Suggested: it counts like any other guess.

5. **Invalid guesses:** For a guess with the wrong number of pegs or an unknown colour, we assume the player does not lose a guess. Should colour names be accepted regardless of capitals or surrounding spaces ("Red", " red ")?
   Suggested: no guess is lost, and only the exact lowercase names are accepted.

6. **Showing the secret:** When a game is finished (won or lost), should the responses include the secret?
   Suggested: yes, always once finished, and never while the game is in progress.

7. **Error messages:** Will children see the `error` text directly, so that it needs child-friendly wording?
   Suggested: yes, use short, plain sentences (for example "Pick 4 colours.").

8. **Keeping games:** Games are held in memory, so a server restart loses them. While the server is running, must every game stay available, or may old or abandoned games be discarded?
   Suggested: keep every game until the server stops.
