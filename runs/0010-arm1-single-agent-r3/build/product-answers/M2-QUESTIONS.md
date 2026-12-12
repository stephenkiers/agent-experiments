# Questions for the product owner: milestone 2

Each question has a suggested answer. "Use the suggestions" is a fine reply.

1. **Who guesses first in a duel?**
   Suggestion: the host, then the two players alternate.

2. **If the first player cracks the code, does the other player get one last turn?**
   Going first is an advantage if the duel ends at once.
   Suggestion: yes, so both get the same number of turns. If only one of them cracks the code, that
   child wins. If both crack it in the same round, it is a draw.

3. **How many guesses does each player get, and what happens if neither cracks the code?**
   Suggestion: 8 each, as in practice mode, and it is a draw.

4. **Can a child change their secret code after setting it, while the other child has not set theirs yet?**
   Suggestion: no. The first code is final.

5. **What happens when a child walks away, so a duel never finishes or sits in the lobby?**
   The contract has no way to leave or cancel a duel.
   Suggestion: do nothing about it in this milestone. Such duels stay until the server restarts.

6. **Can one child have several duels on the go at once**, for example two waiting in the lobby?
   Suggestion: yes, with no limit.

7. **What rules apply to player names?** Children see each other's names in the lobby.
   Suggestion: spaces at the start and end are removed (a name of only spaces is rejected), two
   children may use the same name, and there is no filter for rude words yet.
