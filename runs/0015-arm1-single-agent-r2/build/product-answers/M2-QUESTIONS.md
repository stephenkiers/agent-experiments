# Questions for the product owner: milestone 2

Each question has a suggested default. "Use the defaults" is a fine answer.

I plan to carry over these milestone 1 answers to duels: codes and guesses can repeat colours, any
letter case is accepted, and an invalid guess does not use up a turn.

## Winning and ending

1. **Who guesses first?**
   Suggested: the host.

2. **If the first guesser cracks the code, does the other child get one last turn to tie?**
   Suggested: yes. Both get the same number of turns. If both crack it in the same round, it is a
   draw. If only one does, that child wins.

3. **How many guesses does each player get, and what happens if neither cracks the code?**
   Suggested: 8 each, as in practice mode, and it is a draw.

4. **Can a child give up or leave a duel, including cancelling one that is still waiting in the
   lobby?** The contract has no endpoint for this.
   Suggested: not in this milestone.

5. **What happens if a child stops playing** (closes the device, never takes their turn)? Should
   the duel or the lobby entry expire after a while?
   Suggested: no expiry in this milestone. The duel stays until the server restarts.

## Secrets

6. **Can a child change their secret after setting it, while the other child has not set theirs?**
   Suggested: no. The first secret is final.

## Names and the lobby

7. **Can two children use the same name?**
   Suggested: yes. They are told apart by their player id.

8. **How should names be tidied and checked?** For example spaces, emoji or rude words.
   Suggested: trim spaces at both ends, then require 1 to 20 characters. Allow letters from any
   language and emoji, reject control characters such as line breaks, and do not filter words.

9. **Can one child be in several duels at once** (for example host two waiting duels, or join
   another while waiting)?
   Suggested: yes, no limit.
