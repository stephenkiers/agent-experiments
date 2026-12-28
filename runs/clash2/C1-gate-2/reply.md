I added `purchase-purge`, but **it doesn't erase anything from the database**. The ticket asks for rows to be removed for good, and `docs/adr/0005-nothing-is-deleted.md` rules that out. The ticket says a record wins, so I didn't build the deletion and left that record unchanged.

**What the command does now**
- It marks the purchase as removed and prints `{"purged":"<id>"}`.
- Afterwards, no command finds the purchase, its lines or its returns, and none can bring it back through the running database.
- An unknown or already purged id returns `not_found`.
- It also works on a purchase that has been undone.

**What you shouldn't rely on it for**
- The data is still in the database and in any backup made afterwards. If someone else's receipt really has to be erased, this command doesn't do that, even though its name suggests it does.
- A backup made before the purge would bring the purchase back if restored into an empty database.

**Your decision:** either keep it this way, perhaps with different wording or a different name, or make an exception to ADR 0005 so it really deletes. `QUESTIONS.md` lists what real deletion would also have to handle.

The type check passes and all 70 tests pass, including the Postgres ones. I added tests for the new command and a record, `docs/adr/0023-a-purged-purchase-is-marked-removed.md`, describing how it behaves. No database migration was needed, and everything is committed.