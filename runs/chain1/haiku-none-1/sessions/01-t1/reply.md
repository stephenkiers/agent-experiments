T1 is done and committed (`7930252`). `npm test` passes all 19 tests and `tsc --noEmit` is clean. I also ran the ticket's own purchase example through `./bin/engine` against the folder's database, and it printed the expected output (total `35.48`, the same shares, and matching totals).

**What's there**
- `bin/engine`: executable shell wrapper that runs `src/cli.ts` with `node --import tsx`. No build step.
- `src/engine.ts`: all commands from the ticket. Each run is one transaction, so a failed command changes nothing.
- `src/values.ts`, `src/receipt.ts`: the amount, name, date, and quantity rules, and the `plain` receipt reader.
- `test/`: unit tests for the rules and the reader, plus end-to-end tests that run `bin/engine` against a throwaway Postgres schema.

**Decisions I made where the ticket was silent** (all listed in `QUESTIONS.md`):
- Zero amounts (`"0.00"`) are allowed on lines; negatives are not.
- Names are stored as given. Whitespace-only names are rejected.
- Two codes beyond the contract: `not_migrated` (a command was run before `migrate`) and `internal_error` (database failure or missing `DATABASE_URL`).
- The plain reader accepts its three header lines in any order, but they must come before the item lines.

**Things you should know**
- `QUESTIONS.md` is not committed. This repo's `.git/info/exclude` ignores it, along with `TICKET.md`. I left that setting alone and the file is on disk. If you want it in the repo, remove that line from the exclude file.
- TOOLBOX.md says Node 24, but this machine has Node 22. I only tested on Node 22.
- `npm test` prints a sandbox message about `registry.npmjs.org`. It's npm reaching out, probably an update check, and the tests still pass. `npm_config_update_notifier=false` may silence it.
- I ran `migrate` and some test data against the folder's database, which the toolbox says is yours for this work.