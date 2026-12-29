`person-add` now takes `tax_exempt` (`true` or `false`, default `false`), and people always print it. The work is committed as `561af7b`. All 82 tests pass, none skipped, including the Postgres ones, and the typecheck is clean.

Most of the ticket was already built in an earlier change: `person-set`, and sharing tax only among people who aren't exempt. What was missing:

- **`person-add`:** it ignored `tax_exempt`. It now stores it, and rejects anything other than `true` or `false` with `invalid_input`.
- **Printing:** `person-list` showed the field only when it was `true`, and `person-add` never showed it. Both now always show it.
- **Totals:** the sharing logic is unchanged. I added a test that a discount can't move tax onto an exempt person.

I updated one sentence in ADR 0023. I also changed one older test in `tests/purchases.test.ts` that copied the `person-add` output into its expected `totals`, which don't include the new field.

I wrote three points to `QUESTIONS.md`. **It isn't in the commit**, because this clone's `.git/info/exclude` ignores it and I didn't override that.

- **Past purchases change:** setting or removing someone's exemption also re-shares the tax on their earlier purchases. That is what ADR 0023 already decides. If a card should only count from the day it's set, that needs a new ticket.
- **Totals entries:** the people listed in `totals` and `gift-year` don't include `tax_exempt`. I read "a person prints it" as the `person-*` commands only.
- **Existing gap:** product record P1 says someone can set a person's share of tax or tip by hand, but no command does that. This ticket didn't ask for it, so I didn't build it.