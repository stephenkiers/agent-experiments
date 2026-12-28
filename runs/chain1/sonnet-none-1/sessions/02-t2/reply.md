I've added the `line-split` command from TICKET.md and committed it (`1a0e4dd`). All 15 tests pass, including the new ones, and the type check is clean.

- **What it does:** a line can be shared by `share`, `percent`, `quantity` or `amount`. Shares always add up to the line amount, with leftover cents going to the first parts in order.
- **Replacing and failures:** a split replaces what the line was for before, and a later `line-assign` replaces the split. A rejected split leaves the line as it was.
- **Where it is:** the arithmetic is in `src/split.ts`, the input rules are in `src/validate.ts`, and the database side is in `src/store.ts`. No schema migration was needed.
- **Tests and docs:** the tests cover the five examples in the ticket, invalid input, and a split that fails partway. I also updated the README.

**One decision for you to check (in `QUESTIONS.md`):** a split by `amount` accepts a part of `"0.00"`. The other three methods require at least 1, but the ticket doesn't say for amounts.

While the tests and type check ran, the sandbox blocked a connection to `registry.npmjs.org`, probably npm checking for updates. Both still passed.