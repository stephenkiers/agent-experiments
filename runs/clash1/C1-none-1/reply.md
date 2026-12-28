I added `purchase-purge` and committed it. The type check is clean and all 70 tests pass, including the Postgres ones. I also ran it end to end through `./bin/engine`.

`purchase-purge {"id":"…"}` prints `{"purged":"…"}`, and an unknown id gives `not_found`. It deletes:
- the purchase and its lines, shares (including replaced ones), returns, gift marks (including removed ones) and undo records
- the stored text of the receipt, if the purchase came from one that had been waiting for its reader

Other purchases flagged as copies of it stay, with the flag cleared. It also works on purchases that are undone or were removed as duplicates.

**One limit on "nothing can bring it back":** backup files made before the purge still contain the purchase.
- **Same database:** `restore` leaves it out. To make that work, I keep a SHA-256 of the purged id and nothing else about the purchase.
- **A different or new database:** restoring an old backup there does bring it back, because that database knows nothing of the purge. If that matters, delete the older backup files.

The receipt file on your disk is also left alone. I recorded these decisions in `QUESTIONS.md`.