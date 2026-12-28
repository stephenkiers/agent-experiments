`rule-apply {"force":true}` now also takes lines that are already assigned, and the work is committed. All 68 tests pass, including the Postgres ones, and the type check is clean.

**How it behaves with `force`:**
- Each line that a rule fits becomes wholly for the person or project of the earliest-added rule that fits, with that rule as the reason. This includes lines a person assigned and split lines.
- Lines that no rule fits stay as they are.
- Replaced shares are kept in the history, as they are elsewhere.
- A `force` that isn't `true` or `false` is refused as `invalid_input`.

Without `force`, `rule-apply` works as before. The change is in `src/core/rules.ts` and `src/cli/commands.ts`, with new tests in `tests/rules.test.ts` and `tests/postgres.test.ts`.

**Two choices for you to check**, since the ticket didn't settle them:
- **What `assigned` counts:** it counts every already-assigned line that a rule fits, even one the same rule already holds. Running the forced command twice therefore reports the same number both times, though the second run rewrites nothing.
- **Undone purchases:** `force` leaves their lines alone, so redoing a purchase brings back what was there.

I wrote both up in `QUESTIONS.md`. Your `.gitignore` excludes that file, so it's in the folder but not in the commit.