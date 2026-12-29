C1 is built and committed (`b10f899`). The type check is clean and all 73 tests pass, including the Postgres ones.

**What works now**
- `purchase-add` takes optional `tax` and `tip`. Every purchase prints `items`, `tax`, `tip` and `total`.
- `charge-set` changes either or both. Replaced values are kept in a new `charges` table (migration 0009), since your records say nothing is deleted.
- `totals` shares tax and tip in proportion to each person's and project's items, and the share for unassigned items stays unassigned.
- I added a record, `docs/adr/0023`, and updated 0020 so an undone purchase refuses `charge-set`.

**`QUESTIONS.md` is not in the commit.** A git ignore rule outside the repository's own `.gitignore` excludes it, and I didn't override that. The file is in the folder; to commit it, run `git add -f QUESTIONS.md && git commit -m "C1 questions"`.

**For you to decide**
1. **Setting a share by hand:** your tax-and-tip decision (P1) says a person can do this, but the ticket gives no command for it, so I didn't build one.
2. **Tax-exempt people:** P5 says they carry no tax. Nothing records who is exempt yet, so tax is currently shared among everyone on the bill.
3. **Removed duplicates (older issue, unchanged):** P2 says they can always be fetched by id, but ADR 0016 and the code return `not_found`.

**Choices I made that you might change**
- Returning an item refunds only the item amount. Its tax and tip stay with whoever bought it.
- Duplicate detection, search limits and counts use the new `total`. The same items entered once with a tip and once without are therefore not flagged as duplicates.
- Gift amounts still exclude tax and tip.