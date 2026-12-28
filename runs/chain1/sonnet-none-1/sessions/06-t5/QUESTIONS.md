## T5: rules

1. **Which "spaces" and "letters"?** As for names, a `match` of only whitespace (tabs and line
   breaks too) is refused, and suggestion groups are trimmed of all of it. A rule's `match` is kept
   and compared as typed, so spaces at its ends must be in the description too. Case is ignored in
   every alphabet, the same way `purchase-search` ignores it.
2. **`rule-add` with both `person` and `project`, or neither?** `invalid_input`: a rule is for
   exactly one.
3. **What is "A to Z" beyond a to z?** The language-neutral Unicode order, so `é` sorts next to
   `e` and not after `z`.
4. **Which lines count towards a suggestion?** Every stored line with one share made by hand,
   including a `line-split` with one part, and lines of possible duplicates that are still open.
   "No rule fits" is judged on the group's trimmed description.
5. **Lines stored before rules existed** all say `{"by":"hand"}` if they are for somebody, which is
   how they were assigned.
