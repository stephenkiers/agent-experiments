`rule-apply {"force":true}` now works as the ticket describes, and it's committed (`4f8e217`). The type check passes and all 69 tests pass, including new ones for the forced run in memory and against Postgres.

**What a forced run does**
- Every line that a rule fits becomes wholly for the person or project of the earliest-added rule that fits. This includes lines assigned by hand, by an older rule, or split between several people.
- Lines that no rule fits are left as they are.
- Without `force`, or with `force: false`, it behaves as before.

**Choices I made where the ticket was silent**
- **Count:** `assigned` includes lines that already matched their rule, so running it twice gives the same number. Those lines aren't rewritten.
- **Undone purchases:** they are left alone.
- **Bad values:** a `force` that isn't `true` or `false` returns `invalid_input`.

**No way to reverse it:** a forced run overwrites choices made by hand, including splits, and no command brings them back. The old shares are still in the database, but restoring through the engine means redoing each line with `line-assign` or `line-split`. You may want to run `backup` first on real data.

I wrote these questions and decisions to `QUESTIONS.md`. It isn't in the commit because this repository's local `.git/info/exclude` ignores it, and I didn't override that.