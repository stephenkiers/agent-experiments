# Questions and decisions from the merge of t2, t3 and t4

Nobody was available to answer during the merge, so each open point is written here with the
decision taken. Each can be changed by a person.

## 1. Numbering collided across the branches

Each branch had taken the same numbers. Decided:

- Migration `0002-line-splits.sql` (t2) keeps its number. t3's `0002-returns-and-duplicates.sql`
  is renamed to `0003-returns-and-duplicates.sql`. Migrations run by file name, and both names
  are new, so nothing already applied is affected.
- ADR `0014` is the line split (t2). The purchase search (t4) is now `0015`. The return (t3) is
  now `0016`, and the possible-copy check (t3) is now `0017`.

If another branch was made against the old numbers, its references will need the same renaming.

## 2. A return on a split line

t3 took a return off "the one share" of a line. t2 allows several shares, so the rule had to
cover them. Decided: each share is taken as its own part, using the rule of ADR 0002, with the
leftover cents to the first shares (`returnsPerShare` in `src/core/shares.ts`). This is in
ADR 0016. The line views show each share gross, with `returned` beside it; only `totals` shows
the amounts left after returns. Checked by a test and by the Postgres store.

## 3. A line's `returned` field

t2's split test compared a whole line for exact equality, and t3 added `returned` to a line. The
contract lets objects carry more fields, so `returned` stays and that test now expects it.

## 4. Returns can race on Postgres

The core checks that a line's returns do not go over its amount before inserting. Two
`return-add` runs at the same moment could both pass that check. This was already noted in
`0003-returns-and-duplicates.sql`. It is left as it was; a fix would be a lock or a check
inside the database.

## 5. Data left in the database by smoke tests

While checking the merged engine I ran commands against the database. It now holds a person
"Ana", a project "Kitchen", and one purchase from "E2E Shop" with one line that is split
between them and has a 1.00 return. The engine has no command to remove rows (ADR 0005), so
these stay. The test suite uses its own in-memory store and does not touch them.
