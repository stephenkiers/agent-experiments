I added the `line-release` command and committed it. The type check passes and all 69 tests pass, including three new ones. I also ran it through `./bin/engine` against the real Postgres database, in a temporary schema that I dropped afterwards.

**What it does** (`src/core/rules.ts`):
- It takes the hand assignment off the line and gives the whole line to the earliest-added rule that fits, ignoring undone rules. If none fits, the line is for nobody.
- It returns `conflict` for a line assigned by a rule, a line for nobody, or a line of an undone purchase, and `not_found` for an unknown line.
- The replaced assignment is kept in the database, marked `line-release`. Gift marks and returns aren't touched.

**Choices to check** (both in `QUESTIONS.md`):
- **Split lines:** I treated a split line as assigned by hand, so releasing it removes the whole split.
- **Decision records:** ADR 0018 listed only two times when rules run, so I added `line-release` as a third. I also added releasing to the actions ADR 0020 blocks on undone purchases. Neither goes against what was decided.

The sandbox also blocked a connection to `registry.npmjs.org` while I was running the type check and tests. Nothing needed to be installed, and both passed.