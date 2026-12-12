# Questions for the product owner: milestone 2

Each question has a suggested answer. "Yes to the suggestion" is enough.

## Playing a duel

1. **How many guesses does each player get in a duel?**
   Suggestion: 8, the same as practice mode.

2. **Who guesses first?**
   Suggestion: the host (the child who opened the duel).

3. **If the child who went first cracks the code, does the other child still get their matching turn?**
   Suggestion: yes. Both get the same number of turns. If the second child also cracks the code on
   that turn, it is a draw. If not, the first child wins. (If the second child is first to crack it,
   they win at once.)

4. **If both children use all their guesses and neither cracks the code, what is the result?**
   Suggestion: a draw. How close they got does not matter.

5. **Can a child change their secret code after setting it, while the other child is still choosing?**
   Suggestion: no. The first code set is final.

## Leaving and waiting

6. **What should happen if a child stops playing (closes the app, walks away) in the middle of a
   duel, during setup or on a turn?**
   Suggestion: nothing in this milestone. The duel stays unfinished, with no time limit and no winner.

7. **What should happen to a waiting duel in the lobby if its host has gone away?**
   Suggestion: it stays in the lobby until someone joins or the server restarts. The contract has no
   way to cancel a duel.

8. **Can one child have several duels at once, for example open two waiting duels, or join another
   while their own is still waiting or being played?**
   Suggestion: yes, no limit.

## Names

9. **Can two children use the same name?**
   Suggestion: yes. The game tells them apart by identity, not by name.

10. **How should spaces in a name be treated?**
    Suggestion: remove spaces at the start and end, then require 1 to 20 characters. A name of only
    spaces is rejected.

11. **Other children see these names in the lobby. Should any names be refused, such as rude words,
    or any characters not allowed (emoji, symbols)?**
    Suggestion: no word filter in this milestone. Letters in any language, emoji and symbols are
    allowed. Invisible control characters such as line breaks are refused.
