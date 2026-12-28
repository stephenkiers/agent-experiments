# Open questions, and what was decided

1. **A line made for nobody by hand: may `rule-apply` assign it?** Yes, the ticket says so. It is an
   exception to "a person's choice always wins", recorded in ADR 0006 and 0011.
2. **A person chooses by hand what a rule had already chosen.** It is recorded, and the reason becomes
   `hand`. Such a line then counts towards suggestions.
3. **A split with one part.** It is by hand and has one share, so it counts towards suggestions.
4. **Does a `match` with spaces at its ends keep them?** Yes. It is stored and matched as typed.
5. **What does "fits that description" test for a suggestion?** The group's description, trimmed and in
   small letters. A rule that needs a space at an end of the line does not stop a suggestion.
6. **What is "A to Z" beyond plain letters?** The order of the character codes, the same on every
   machine. So accented letters come after "z".
7. **The two small Greek sigmas** count as the same letter, in rules and in grouping, as in search.
