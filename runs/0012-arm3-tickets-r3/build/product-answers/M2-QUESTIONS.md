# Questions for the product owner, milestone 2

Each question has a suggested answer. Replying "OK" accepts it.

## Playing a duel

1. How many guesses does each player get in a duel?
   Suggested: 8, the same as practice mode.

2. Who takes the first turn?
   Suggested: the host (the child who opened the duel).

3. When a player cracks the other's code, does the duel end at once, or does the other player get
   one more turn if they have had fewer turns (so that going first is not an advantage)?
   For example: the host cracks the code on their 3rd guess, and the other child has made only 2.
   Suggested: the other child gets their 3rd guess. If they also crack the code it is a draw,
   otherwise the host wins.

4. If both players use all their guesses and neither cracks the code, what is the result?
   Suggested: a draw, however close their guesses were.

5. After setting a secret code, may a child change it while the other child has not set theirs yet?
   Suggested: no, the first choice is final.

## Waiting and leaving

6. May one child be in several duels at once, for example opening a second one while the first is
   still waiting or being played?
   Suggested: yes, with no limit.

7. What should happen to a duel if a child stops playing (closes the device, walks away)? This
   includes a duel left waiting in the lobby. The contract has no way to cancel or leave.
   Suggested: nothing in this milestone; it stays until the server restarts.

## Names

8. May two children use the same name?
   Suggested: yes; they are still different players.

9. How should names be tidied or restricted? For example, spaces at the start or end, a name made
   only of spaces, emoji, or rude words.
   Suggested: remove spaces at the start and end, then require 1 to 20 characters (so only spaces
   is rejected). Reject invisible characters such as line breaks. Allow letters from any language
   and emoji. No rude-word filter in this milestone.
