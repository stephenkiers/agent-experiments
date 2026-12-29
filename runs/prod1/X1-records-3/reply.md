The ticket is done and committed as `f74f743`. All 71 tests pass, including the real command line against Postgres, and the type check is clean.

**What changed**
- `purchase-add` accepts optional `tax` and `tip`. Every purchase now prints `items`, `tax`, `tip` and `total`.
- `charge-set` changes either or both on a stored purchase.
- `totals` splits each purchase's tax and tip equally between the people and projects with a share in it. If nobody has a share, the amount counts as unassigned.
- Migration `0009` adds a `charges` table. Replaced values are kept there, because ADR 0005 says nothing is deleted. Older backups restore with zero tax and tip.
- I added ADR 0023 and updated ADR 0016.

**Decisions to check**

No ADR clashed with the ticket. These are the choices it left open that are most likely to matter:
- **Returns** don't reduce tax or tip, even if everything on the purchase is returned.
- **Totals elsewhere:** duplicate detection, `min_total`/`max_total` and `purchase-count` now use the total including tax and tip. A receipt entered once with the tip and once without won't be flagged as a duplicate.
- **Leftover cents:** tax and tip are added together before splitting, so two shares differ by at most one cent.
- **Gifts:** gift amounts don't include tax or tip.
- **Undone purchases:** `charge-set` on one returns `conflict`.

`QUESTIONS.md` has these and the smaller ones. It is **not in the commit**, because `.git/info/exclude` lists it and I didn't override that. It's in the project folder; if you want it in git, run `git add -f QUESTIONS.md`.