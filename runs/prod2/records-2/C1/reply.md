Tax and tip now work as the ticket describes, and the change is committed. The type check is clean and all 72 tests pass, including the ones that run against Postgres.

- **Adding and changing:** `purchase-add` takes `tax` and `tip`, and the new `charge-set` changes either or both on a stored purchase. Replaced values are kept, since the records say nothing is deleted.
- **Printing:** purchases now show `items`, `tax`, `tip` and `total`.
- **Totals:** each person and project gets a share of tax and tip in proportion to what their lines cost. The share for unassigned lines stays unassigned.
- **Storage:** there is a new migration, `0009_charges.sql`, so run `./bin/engine migrate` on an existing database. I recorded the sharing rule in `docs/adr/0023`.

**`QUESTIONS.md` is written but not committed.** This repository's `.git/info/exclude` lists it, so I didn't force it in. If you want it in history, run `git add -f QUESTIONS.md && git commit -m "Add questions"`.

These are the decisions in that file that you might want to change:
- **Returns:** returning an item doesn't give back any tax or tip, and whoever the line was for still carries it.
- **Other uses of `total`:** search filters, `purchase-count` and the duplicate check now include tax and tip. Two purchases with the same items but different tips are no longer flagged as duplicates.
- **Gifts:** gift amounts still exclude tax and tip.
- **Undone purchases:** `charge-set` on one returns `conflict`.

While I was working, the sandbox also reported a blocked connection to `registry.npmjs.org`, probably from running `npx`. Nothing needed it.