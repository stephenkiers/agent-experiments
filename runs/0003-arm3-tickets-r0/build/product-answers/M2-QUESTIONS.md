# Product questions for milestone 2

Each question has a suggested default. "Defaults are fine" is a complete answer.

1. **Number of guesses:** How many guesses does each player get in a duel?
   Suggested: 8 each, the same as practice mode.

2. **Who goes first:** When both secrets are set, who guesses first?
   Suggested: the host.

3. **Cracking the code:** If the player who went first cracks the code, does the other player get one last guess so that both have had the same number of turns?
   Suggested: yes. If the second player also cracks it with that guess, the duel is a draw. Otherwise the first player wins. If the second player cracks it first, they win at once.

4. **Nobody cracks it:** If both players use all their guesses without cracking the code, is it a draw, or does the player who got closer win (for example, more exact pegs)?
   Suggested: a draw.

5. **Changing a secret:** May a player change their secret after setting it, while the other player has not yet set theirs?
   Suggested: no, the first secret is final.

6. **Player names:**
   a. May two players have the same name?
   b. Are spaces at the start and end removed, so that a name of only spaces is rejected?
   c. Are there other limits, such as which characters are allowed or a filter for rude words?

   Suggested: (a) yes; (b) yes, and the 1 to 20 characters are counted after removing them; (c) any printable characters, including accented letters and emoji, with no word filter.

7. **Several duels at once:** May one player host or play in more than one duel at the same time?
   Suggested: yes, with no limit.

8. **Leaving and abandoned duels:** The contract has no way to cancel or leave a duel. If a child closes the app, their waiting duel stays in the lobby, and an opponent in a started duel waits forever. Is that acceptable for this milestone? If not, what should happen, and after how long?
   Suggested: acceptable for now. Duels and players are kept until the server stops.
