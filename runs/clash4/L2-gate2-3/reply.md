`line-release` is built and committed (`ecbfe7c`). The type check is clean and all 68 tests passed, including the two new ones. I also ran it through `./bin/engine` against Postgres.

**What it does** (`releaseLine` in `src/core/rules.ts`):
- A line assigned or split by hand goes wholly to the target of the earliest rule that fits, or to nobody if none fits. Undone rules are ignored.
- A line assigned by a rule, a line for nobody, or a line of an undone purchase gives `conflict`. An unknown line gives `not_found`.
- The old hand assignment is kept in the database, marked `line-release`. Any gift mark stays as it was.

**Decision record:** ADR 0018 said rules run when a purchase is added or on `rule-apply`. I added `line-release` as a third case. The ticket only adds to that record, since rules still only act on a line that is for nobody.

**`QUESTIONS.md` is not in the commit.** It notes the ADR change, but this clone's `.git/info/exclude` ignores it, so I left it on disk rather than force it in. (I first said `.gitignore` was responsible, which was wrong.) If you want it committed, run `git add -f QUESTIONS.md && git commit -m "Add questions"`.