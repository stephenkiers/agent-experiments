# Questions and decisions

Written during T5 (rules, suggested rules, reasons). Nobody was available to answer, so these are
the choices made. Each can be changed.

1. **Does a suggestion's "no rule fits" check use the group's description or the raw lines?**
   Decided: the group's description (small letters, no spaces at either end). A rule fits when
   that text contains the rule's match, in small letters.

2. **Is a rule's `match` trimmed?**
   Decided: no. It is stored and printed as given. Fitting is a plain substring test, so a match
   with a space at either end only fits descriptions that have that space too. The only check is
   that it has at least one character that is not a space.

3. **Lines stored before T5 that already have an owner.**
   Decided: they get reason `{"by":"hand"}`. Every owner set before T5 came from a person or
   project naming it by hand. This is done by `migrate`, and only touches lines with no reason yet.

4. **Sort order for `rule-suggest`.**
   Decided: "A to Z" is plain code-unit order on the lower-case `match` text.

5. **`rule-add` output shape.**
   Decided: `{"id","match","person"}` or `{"id","match","project"}`, with only the owner field
   that was given.

6. **Split lines and rules.**
   Decided: a split line's reason is `{"by":"hand"}`. Rules never change it, and it does not count
   toward suggestions.

7. **`QUESTIONS.md` history.**
   The commit before this one ("Uncommitted work") deleted the QUESTIONS.md that held the T4
   decision on returns against split lines. This file was recreated fresh for T5. If the old
   content should be kept, restore it from git history.
