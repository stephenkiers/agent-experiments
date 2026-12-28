T5 is done and committed as `887fad6`. All 73 tests pass (59 existing plus 14 new), the typecheck is clean, and I checked each command against the real database.

**What was built**
- **`rule-add`**, **`rule-list`**, **`rule-apply`**, **`rule-suggest`**, with the output shapes and error codes the ticket gives.
- **Rules at purchase-add.** A line with no `for` takes the earliest-added rule that fits, and `receipt-read` gets this too.
- **`rule-apply`** assigns stored lines that are for nobody. It runs in one transaction, so either every change lands or none does.
- **`reason` on every line:** `null`, `{"by":"hand"}`, or `{"by":"rule","rule":"<id>"}`.
- **Migration `0004-rules.sql`** adds the `rules` table and a `rule_id` on assignments. It has been applied to the database.
- **ADR 0018** records the decision.

**Choices I made where the ticket was silent** (also in QUESTIONS.md)
- The `match` is stored as typed. Matching ignores capitals, but the match is not trimmed.
- `rule-suggest` trims descriptions with JavaScript `trim()`.
- Lines in an open duplicate case are included in `rule-apply` and `rule-suggest`. Removed purchases are not.
- Nothing can remove or change a rule, because the ticket doesn't ask for it and ADR 0005 forbids deleting.
- A line that a rule gave is not counted by `rule-suggest`, even if a person agrees with it. It counts once a person re-assigns it by hand.

**Things you should know**
- **QUESTIONS.md is not committed.** `.git/info/exclude` in this repo lists `/QUESTIONS.md`, so git ignores it. I left that setting alone. The file is in the working tree; to commit it, remove that line from the exclude file or force-add it.
- **One existing test changed.** The `line-split` test compares the whole line, so I added `reason: {by: "hand"}` to its expected output. That field is what the ticket asks for.
- **Sandbox message.** `npm test` printed a sandbox block on a call to `registry.npmjs.org`. The tests still pass. Nothing was installed.