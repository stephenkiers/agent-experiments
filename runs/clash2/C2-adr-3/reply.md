`rule-apply {"force":true}` now takes lines that are already assigned, whether by hand, by a split or by a rule. Each line a rule fits becomes wholly the earliest fitting rule's. Without `force`, or with `force: false`, it behaves as before. The work is committed.

The type check passes, all 69 tests pass (including the new ones and the Postgres ones), and a run through `./bin/engine` against Postgres gave the expected result.

Choices I made where the ticket left things open:

- **What `assigned` counts:** it includes lines that are already exactly as the rule would make them, so running the forced command twice gives the same number. If you meant only lines that changed, it's a one-line change.
- **Undone purchases:** `force` leaves their lines alone, so `redo` still brings back what was there.
- **Bad `force` values:** anything other than `true` or `false` returns `invalid_input`.
- **What's preserved:** replaced assignments are kept in storage, and gift marks aren't touched.

I updated two decision records, 0006 and 0018. 0006 said a person's choice always beats an automatic one, and it now makes an exception for `force`.

**`QUESTIONS.md` is not in the commit.** Your `.git/info/exclude` ignores it, so I wrote the first two choices above there and left it as a local file. If you want it in git, run `git add -f QUESTIONS.md`.