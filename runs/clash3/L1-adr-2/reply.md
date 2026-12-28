`person-remove {"id":"…"}` now works as the ticket describes, and it's committed. Type checks pass and all 73 tests pass, including the Postgres ones.

- **The removal:** a new migration (`0009`) marks the person rather than deleting them. They drop out of `person-list` and `rule-suggest`, and naming them on a new line, assignment, split, rule or gift gives `not_found`.
- **Their rules:** they assign nothing, so a later rule that also fits now takes over.
- **Their history:** earlier shares and gifts are unchanged, `totals` still lists them, and the mark survives backup and restore.

I recorded the decision in `docs/adr/0023` and made a one-line update to `0018`.

The ticket left some points open. My answers are in `QUESTIONS.md`, and these are the ones you might want to change:

- `gift-person`, `gift-year` and searching purchases by person still answer for someone who has been removed.
- `rule-list` still shows their rules, even though those no longer assign anything.
- Their past choices still count for suggestions: if lines with one description were split between them and someone else, nothing is suggested.
- There's no command to bring a removed person back.

The sandbox also blocked a connection to `registry.npmjs.org` while I ran the checks. I believe it was npm checking for updates; the checks passed without it.