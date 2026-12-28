`person-remove` is built and committed. The type check is clean and all 71 tests pass, including the Postgres ones.

**What it does**
- The person is marked as removed, not deleted, because ADR 0005 says nothing is deleted. A new migration, `0009_person_removal.sql`, adds that mark.
- They no longer appear in `person-list` or `rule-suggest`. Assigning or splitting a line to them, or naming them in a rule or gift, gives `not_found`.
- Rules that name them now assign nothing, so a later rule that matches the same line can apply.
- Their past shares and gifts are unchanged, and `totals` still lists what they owe.

**One thing for you to check:** ADR 0005 also says "lists leave marked records out unless asked for them". I took that to mean listing commands such as `person-list`, not `totals`, which adds up money, so I built what the ticket asks. If you meant the record to cover `totals` too, then the ticket clashes with it and that part needs your decision.

**Other choices I made**, where the ticket didn't say:
- `totals` still lists a removed person who owes nothing, at zero.
- `gift-year`, `gift-person` and searching purchases by person still work for them.
- `rule-list` still shows rules that name them.
- There is no command to bring a removed person back.

These are all in `QUESTIONS.md`. I also added ADR 0023 to record how removal works, and updated one sentence in ADR 0018 about which rule wins.