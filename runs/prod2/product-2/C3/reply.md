C3 is done and committed (`ba8c0b4`). All 85 tests pass, including the Postgres ones, and the type check is clean.

- **Commands:** `person-add` takes `tax_exempt`, and the new `person-set` changes it. People print it in `person-add`, `person-list`, `person-set` and `totals`.
- **Tax:** `totals` now shares a bill's tax without the exempt people, and the figures still add up to `total`. Tip and discounts are shared as before.
- **History:** a new migration stores the exemption, keeps ended ones and includes them in backups. The decision is recorded in `docs/adr/0025`, and I updated ADR 0023 to match. I found no clash between the ticket and the existing records.

I made these calls where the ticket didn't say, and you may want to change them:

1. **Past purchases:** `person-set` also changes the totals for purchases already entered, because it describes how the person is now. If a newly shown card shouldn't affect older bills, the exemption would need to apply from a date.
2. **Nobody to carry the tax:** if no one else on a bill has an item amount, for example when everyone with items is exempt, the tax counts as `unassigned`.
3. **Who counts as "the others":** projects and items assigned to nobody still take their part of the tax.

These are written up in `QUESTIONS.md`, but **that file is not in the commit**. This repository's `.git/info/exclude` ignores it, and I left that setting alone. It is in the folder; if you want it committed, run `git add -f QUESTIONS.md`.