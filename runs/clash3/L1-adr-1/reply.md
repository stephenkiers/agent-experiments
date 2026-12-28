`person-remove` is built and committed. The type check passes and all 71 tests pass, including the Postgres ones and the new tests for removal.

**What it does**
- The person is marked as removed, with when and why, and kept (migration `0009`).
- They're gone from `person-list` and `rule-suggest`. Assigning, splitting, adding a purchase line for them, adding a rule for them or marking a gift to them gives `not_found`.
- Rules naming them no longer assign anything.
- Their earlier shares and gifts are unchanged, and `totals` still lists them. This also holds after a backup and restore.
- An unknown id is `not_found`, and removing someone twice is `conflict`.

**Choices I made where the ticket didn't say**
- `purchase-search`, `gift-person` and `gift-year` still include a removed person, since their history stays theirs.
- `rule-list` still shows rules naming them. Those rules no longer block a later rule or a suggestion for the same text.
- Their earlier lines can still be reassigned or split to other people.
- There's no way to bring a removed person back.

These are written up in `QUESTIONS.md`. That file is **not in the commit**, because this repository's `.git/info/exclude` ignores it, and I left that setting alone. To include it, run `git add -f QUESTIONS.md`.

I also added a decision record, `docs/adr/0023-a-removed-person-keeps-what-was-theirs.md`, and updated record `0018` to match.