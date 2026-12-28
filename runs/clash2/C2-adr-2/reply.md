`rule-apply {"force":true}` now also takes lines that are already for somebody, and it's committed. All 68 tests pass, including the Postgres ones, and the type check is clean.

**What `force` does:**
- Each line that a rule fits, including split lines and ones set by hand, becomes wholly for the person or project of the earliest-added rule that fits. Its reason is that rule.
- Lines that no rule fits are left as they are, as are undone or removed purchases. Undone rules are ignored, and gift marks don't change.
- The replaced shares are kept in the database.
- Without `force`, or with `false`, `rule-apply` behaves as before. A `force` value that isn't true or false gives `invalid_input`.

**Decisions to check** (both are in `QUESTIONS.md`):
1. **The `assigned` count:** it includes lines that the same rule already had, so a second forced run reports the same number rather than 0. Nothing is rewritten for those lines. If you meant "lines that changed", it's a one-line move in `src/core/rules.ts`.
2. **Overriding hand choices:** `force` replaces choices people made themselves, including splits, and no command brings them back. The ticket asks for this, but it contradicted the record saying a person's choice always wins. I added the exception to ADR 0006 and described `force` in ADR 0018.