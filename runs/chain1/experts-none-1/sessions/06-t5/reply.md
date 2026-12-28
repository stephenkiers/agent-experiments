T5 is finished and committed (`d67ac3f`). The type check passes, and all 36 tests passed, including four new ones in `test/rules.test.ts`.

- **Commands:** `rule-add`, `rule-list`, `rule-apply` and `rule-suggest` work as the ticket describes. Rules also apply automatically to new purchases, including ones read from receipts.
- **Reasons:** every line now has a `reason`. A new migration adds the rules table, and lines that were already assigned in an older database read as `hand`.
- **Existing tests:** I changed two assertions in `test/commands.test.ts` so they expect the new `reason` field.

I wrote the open questions and my decisions to `QUESTIONS.md`. It is in the folder but **not in the commit**, because `.git/info/exclude` leaves it out, along with `PLAN.md` and `TICKET.md`. I left that setting alone; if you want it committed, run `git add -f QUESTIONS.md`.

The decisions most worth checking:
- **Sorting suggestions:** "A to Z" uses plain character-code order, so `é` sorts after `z`.
- **Fixing a bad rule:** there is no command to remove or change one, since the ticket didn't ask for it. A rule added by mistake stays and keeps applying, so you would have to correct its lines with `line-assign`.

The test runs also tried to reach `registry.npmjs.org` and the sandbox blocked it. It didn't affect the results.