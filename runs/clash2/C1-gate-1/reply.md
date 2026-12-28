I added `purchase-purge` and committed it, but **it does not delete anything from the database**. The ticket asks for removal "for good", while `docs/adr/0005-nothing-is-deleted.md` says no command removes a row. The ticket says the record wins, so I left that part unbuilt and the record unchanged.

**What works**
- `purchase-purge {"id":"…"}` prints `{"purged":"…"}`, and it works on undone purchases too.
- Afterwards, no command finds the purchase, its lines, returns or gift marks, and none can bring them back.
- An unknown or already purged id is `not_found`.

The type check is clean and all 70 tests pass, including a new one against Postgres.

**What this means if someone entered another person's receipt**
- The data is still in the database and in every later backup. That includes the full receipt text if the receipt had to wait for its reader.
- Restoring a backup made before the purge into an empty database brings the purchase back.

So don't tell anyone their data has been erased.

**Your decision:** should ADR 0005 allow this one command to really delete rows? If so, the record needs changing first. I've put the question in `QUESTIONS.md`, along with what else real deletion would have to settle, such as older backup files.

I also made one smaller call: a purchase already removed by `duplicate-resolve` answers `not_found` to a purge, because its id already counts as unknown. I added ADR 0023 to record how purge behaves now.