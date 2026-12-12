# Questions for milestone 2

Each question has a suggested default. "Use the defaults" is a fine answer.

1. How many guesses does each player get in a duel?
   Suggested: 8, the same as practice.

2. Who takes the first guess?
   Suggested: the host.

3. When a player cracks the code, does the duel end at once, or does the other player still get a
   guess so that both have had the same number of turns?
   Suggested: if the player who went first cracks it, the other gets one last guess. If they crack it
   too, it is a draw; otherwise the first player wins. If the player who went second cracks it, they
   win at once.

4. If both players use all their guesses and neither cracks the code, what is the result?
   Suggested: a draw.

5. After setting a secret code, may a child change it while the other child has not set theirs yet?
   Suggested: no, the first choice is final.

6. May a child be in more than one duel at a time, for example waiting in the lobby in one while
   playing in another?
   Suggested: a child may have only one waiting duel of their own, but is otherwise not limited.

7. What should happen if a child stops playing (closes the device or walks away)? The contract has
   no way to leave or cancel a duel. Should a waiting duel disappear from the lobby, or an unfinished
   duel be ended, after some time without activity?
   Suggested: no time limits in this milestone. Duels stay until the server stops.

8. Are there any rules for player names beyond 1 to 20 characters? In particular: may two children
   use the same name, is a name of only spaces allowed, and should rude words be blocked?
   Suggested: duplicates are allowed; spaces at the start and end are removed, so a name of only
   spaces is rejected; no word filter.
