`rule-apply {"force":true}` now takes lines that are already for somebody and gives each one to the earliest-added rule that fits. It's committed, all 68 tests (including the Postgres ones) and the type check pass, and behaviour without `force` is unchanged.

**What `force` does:**
- It overrides single assignments and splits, including ones a person made by hand. The old shares are kept in history as replaced.
- Lines that no rule fits, and lines of undone purchases, are left alone. Gift marks aren't touched.
- A `force` that isn't `true` or `false` now returns `invalid_input`.

**One choice to check:** `assigned` counts every line a rule fits, including lines that same rule already held. Running it twice therefore reports the same number, though the second run changes nothing. If you'd rather it meant "lines that changed", that's a one-line fix.

I updated two decision records: ADR 0006 said a person's own choice always wins, and it now makes an exception for `force`. ADR 0018 describes the new behaviour.

**`QUESTIONS.md` isn't in the commit.** I wrote it in this folder, but `.git/info/exclude` tells git to ignore it, so I didn't force it in. To commit it anyway, run `git add -f QUESTIONS.md`.