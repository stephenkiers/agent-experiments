T1 is done and committed as `3b03871`. `npm test` exits 0 with 23 tests passing, including a Postgres run of the same flow. The type check is clean.

**What's built**
- **CLI:** `./bin/engine <command> ['<json>']` covers every command in the ticket. It is a shell script that starts Node with the `tsx` loader from `node_modules`, so there is no build step.
- **Core:** amounts are whole cents, and ids and time come from injected stand-ins. Purchases, lines, shares, `line-assign`, totals and receipts follow the ticket's output shapes.
- **Storage:** all SQL is in `src/storage/`. The schema is numbered migration `0001-engine.sql`. Replaced line assignments are marked and kept, never deleted.
- **Reader:** `plain` parses the receipt text. `receipt-read` passes the result through the same checks as `purchase-add`.
- **Checks:** I ran the CLI against the real database. It covered migrate (run twice), person and project add, a purchase with three lines, reassignment, totals, a receipt, and the `not_found` and `invalid_input` paths.
- **Records:** ADRs 0011–0013 record the assignment history, the reader shape, and the no-build CLI.

**Choices I made where the ticket was open** (also in `QUESTIONS.md`)
- "Blank" means any whitespace. Names are stored as given, not trimmed.
- The receipt header lines must come in the order `merchant`, `date`, `currency`.
- `"for": null` counts as left out. `"for": {}` is invalid.
- Unexpected failures, such as an unreachable database, report a new code, `internal_error`.

**Things you should know**
- `QUESTIONS.md` is written but not committed. `.git/info/exclude` contains `/QUESTIONS.md`, so git ignores it. I didn't change that setting. If you want the file in the repo, remove that line and commit it.
- TOOLBOX.md says Node 24, but this machine runs Node 22. Everything was tested on 22.
- `npx` tries to reach the network, which is blocked, so I called the local `tsc` and `node` directly.