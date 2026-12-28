The engine in `TICKET.md` is built and committed: every command in it works through `./bin/engine`. All 17 tests pass with `npm test`, and the type check is clean.

- **Database:** I haven't run `migrate` on your real database, so it is still empty. Run `./bin/engine migrate` once before anything else. The tests use their own temporary schemas and drop them afterwards.
- **Extra error code:** I added `internal`, for faults that aren't the caller's, such as the database being down. None of the contract's codes fit that case.
- **Open questions:** `QUESTIONS.md` lists seven things the ticket left open and what I decided. For example, `null` does not count as leaving a field out, and duplicate names are allowed. This folder's git settings (`.git/info/exclude`) ignore that file, so it is here but not in the commit.
- **Node version:** `TOOLBOX.md` says Node 24, but this machine runs 22.22.2. I only tested on 22.22.2.

`README.md` covers how to run the engine and where things are in the code. New receipt layouts go in `src/readers/`, one file each; `src/receipts.ts` always uses `plain` for now, so a second reader will also need a way to choose between them.