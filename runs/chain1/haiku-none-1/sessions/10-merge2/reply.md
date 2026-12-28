t6, t7 and t8 are merged into `main`, and the merged tree passes its typecheck and all 78 tests.

- **Merge order:** t6, then t7, then t8, each with `--no-ff`. Main is at `5a6d56f`.
- **Conflicts:** three kinds, all additions on both sides, in `src/db.ts` and `src/engine.ts`. I kept both sides in every case. Where t7 and t6 each ended a function, I closed the first one, and in the t8 merge I put `reader` next to `undone` in the purchase columns.
- **Checks:** `./bin/engine migrate` prints `{"ok":true}`. `undo-list` returns `[]`. An unknown command and bad input return the contract error codes with exit 1. `bin/engine` is still executable. The test run covers the three branches together.
- **Tooling:** `npx tsc` tried to reach the npm registry and was blocked by the sandbox, so I used `node_modules/.bin/tsc` for the typecheck.
- **Open questions:** none. I did not write `QUESTIONS.md`, since nothing in the ticket or the code was left open.