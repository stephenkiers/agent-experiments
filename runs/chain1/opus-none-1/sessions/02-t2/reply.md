`line-split` now works in all four ways (`share`, `percent`, `quantity`, `amount`), and the work is committed on branch `t2`. The type check and all 20 tests pass.

- **Splitting:** the rules and the cent rounding are in the new `src/splits.ts`. The shares always add up to the line amount, even for very large amounts.
- **Storing:** `line-assign`, `line-split` and `purchase-add` now all save shares through the same code. A split replaces an assignment and the other way round, and a refused split leaves the line as it was. The database already allowed several shares per line, so there is no new migration step.
- **Tests:** the new ones cover every example in the ticket, the refused inputs, `totals`, and switching between splits and assignments.

The ticket left two things open. I noted both decisions in `QUESTIONS.md`:
- **Two errors at once:** if a split has bad values and also names an unknown person or project, it reports `invalid_input`.
- **Zero amounts:** a part of `"0.00"` is allowed when splitting by `amount`.

`QUESTIONS.md` is in the folder but not in the commit, because this checkout's `.git/info/exclude` lists it. To commit it anyway, use `git add -f QUESTIONS.md`.