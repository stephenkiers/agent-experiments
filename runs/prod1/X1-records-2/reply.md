Tax and tip are built as the ticket describes and committed (`76d8b68`). The type check passes and all 72 tests pass, including those that run the command line against Postgres.

- **Purchases:** `purchase-add` accepts `tax` and `tip`, and purchases now print `items`, `tax`, `tip` and the new `total`.
- **`charge-set`:** it sets either or both. The replaced values are kept, because `docs/adr/0005` says nothing is deleted.
- **`totals`:** tax and tip are split equally between the people and projects with a share in the purchase. If nobody has a share, both count as `unassigned`.
- **Older data:** existing purchases get zero tax and tip, and backups made before this change still restore.
- **Records:** I added `docs/adr/0023` and updated `0020`, so an undone purchase also refuses `charge-set`.

**`QUESTIONS.md` is not in the commit.** It's saved in the folder, but `.git/info/exclude` tells git to ignore it, and I didn't override that. If you want it committed, run `git add -f QUESTIONS.md && git commit -m "Add questions"`.

These are the decisions in it most worth checking:

- **Returns:** returning items gives back no tax or tip, even if every line is returned. Use `charge-set` to record refunded tax.
- **Duplicates and search:** both now use the total including tax and tip, so two otherwise identical purchases with different tips aren't flagged. `charge-set` doesn't re-check for duplicates.
- **Gifts and receipts:** gift amounts leave out tax and tip, and receipt readers don't read them.