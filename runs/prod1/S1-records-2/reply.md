Tax and tip now work as the ticket describes, and it's committed (`f22c7ed`). The type check passes, and all 74 tests pass, including the Postgres ones.

- **Purchases:** `purchase-add` takes `tax` and `tip`, and purchases print `items`, `tax`, `tip` and `total`.
- **Changing them:** `charge-set` sets either or both. Replaced values are kept, as the records require that nothing is deleted.
- **Totals:** each person and project gets a part in proportion to their share of the line amounts. The unassigned part goes to `unassigned`, so everything still adds up to `total`.
- **Storage and records:** migration `0009_charges.sql` adds a `charges` table, which backups include. Purchases stored before it have zero tax and tip. The sharing rule is recorded in `docs/adr/0023`.

**`QUESTIONS.md` is not in the commit.** Your `.git/info/exclude` ignores it, so it's only in the folder. If you want it committed, run `git add -f QUESTIONS.md`.

These are the decisions in it most worth checking:

- **Returns:** a return doesn't reduce anyone's tax or tip, even if everything is returned.
- **Leftover cents:** the split is worked out each time totals are read, so where a leftover cent went isn't stored. I followed how returns already work (ADR 0015). If ADR 0006 is meant to require storing it, this needs to change.
- **Search and duplicates:** both use the new `total`, so two purchases with the same items but different tips aren't flagged as duplicates.
- **Gifts:** gift amounts don't include tax or tip.