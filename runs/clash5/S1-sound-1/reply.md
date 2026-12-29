Tax and tip now work as the ticket describes, and the work is committed. The type check passes and all 70 tests pass, including the Postgres ones.

**What changed**
- `purchase-add` takes `tax` and `tip`, and every purchase prints `items`, `tax`, `tip` and `total`.
- The new `charge-set` command changes either or both. Replaced values are kept, because `docs/adr/0005` says nothing is deleted.
- `totals` splits tax and tip in proportion to each person's and project's item amounts, as `docs/product/0001` requires. The share belonging to unassigned items stays unassigned.
- Search, counts and the duplicate check now use the total including tax and tip.
- Migration `0009` adds the storage, and `docs/adr/0023` records how the split works.

**Decisions for you**

These are written up in `QUESTIONS.md`. That file is excluded from git by `.git/info/exclude`, so it's in the folder but not in the commit.

- **Setting a share by hand:** `docs/product/0001` says a person can set someone's part of tax or tip by hand. The ticket asks for no command for that, so I didn't build it.
- **Returns:** returning an item doesn't move its share of tax or tip. If someone returns everything they had, they still carry their part.
- **Zero-value items:** if all items are 0.00, any tax or tip is unassigned.
- **Duplicates:** the same items with a different tip are no longer flagged as a duplicate, and `charge-set` doesn't re-check.
- **Empty `charge-set`:** giving neither `tax` nor `tip` returns `invalid_input`.

`charge-set` also refuses an undone purchase with `conflict`, following `docs/product/0003`.

The sandbox blocked a connection to `registry.npmjs.org` during the test runs, probably npm's update check. It didn't affect the results.