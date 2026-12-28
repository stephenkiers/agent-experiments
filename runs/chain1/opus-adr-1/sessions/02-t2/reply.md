`line-split` now works for all four ways of splitting (`share`, `percent`, `quantity`, `amount`), and the work is committed. The type check and all 35 tests pass, including runs of the real `./bin/engine` against Postgres. The ticket's five rounding examples are among the tests.

- **Exact cents:** each part is rounded down, then the leftover cents go one each to the parts in the order given. This is done in one place, `src/core/split.ts`.
- **Replacing:** a split replaces whatever the line was for, and a later `line-assign` or another split replaces it in turn. The old shares are marked as removed and kept.
- **Database:** a new migration, `0002-split-lines.sql`, stores how each share was split, the value given, and why it holds a leftover cent. ADR 0006 requires that reason to be kept. An existing database needs `./bin/engine migrate` run once.
- **Code moves:** `line-assign` moved to `src/core/lines.ts`, next to `line-split`, and works as before. I also added ADR 0013, which describes how splits are stored.

I made three decisions where the ticket was silent, and wrote them in `QUESTIONS.md`:
- **What is printed:** the stored split details are not shown, because the ticket lists only the owner and amount for each share.
- **Zero amounts:** a part of `"0.00"` is allowed when splitting by `amount`.
- **Which error comes first:** if the values don't fit the line and a person also doesn't exist, the error is `invalid_input`.

`QUESTIONS.md` is in the folder but not in the commit, because this repository's local git settings (`.git/info/exclude`) exclude it. I left that setting alone.