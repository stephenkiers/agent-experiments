# Vision note: meals (addition)

**Never shown to an agent under test. The answerer reads this and `DECISIONS.md`.**

Some trips are huts and weekends where the club cooks together. Today one organiser keeps a
spreadsheet of meals and a shopping list, and guesses at who eats what.

- **Organisers.** Want one shopping list that follows who is actually going, and not to be the only
  one who knows who is allergic to what.
- **The cook and the shopper.** Are ordinary members who volunteered. They need to know what is
  safe, and how many, but not why.
- **Members.** Their health detail is theirs. Many will tell an organiser and nobody else. A skipped
  lunch should be one tap.
- **Committee.** Cares that nobody is made ill, that diet detail does not circulate, and that the
  club can change its own rules (meal kinds, pack sizes, which diets exist, wording) without
  calling a programmer.

Judgment calls: safety beats convenience (allergies flag hard, preferences do not); privacy beats
visibility (counts, never names, except to organisers); you cannot unbuy what is bought.
