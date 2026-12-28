# Questions and decisions

Written during T9 (every currency has its own decimals). Nobody was there to answer, so each item
says what was decided. Please confirm or redirect.

## A yen or won amount that is not a whole number of yen

Stored amounts were in cents, so a yen or won amount stored as, say, `12.50` cannot keep its value
at zero decimals. Migration 0008 stops with an error rather than round it, and a backup of version 1
is refused the same way. Decision: stop and leave the data alone. If such rows exist, they need a
person to decide what they are worth before the migration can run.

## Amounts stored as text in split parts

Split parts given by amount keep the text the caller gave (`value`). Migration 0008 rewrites that
text to the currency's decimals (`"600.00"` yen becomes `"600"`, `"1.25"` dinars becomes
`"1.250"`). Nothing prints that text today, but it is kept consistent with the amounts.

## Column names

The columns still read `amount_cents`, although they now hold the smallest unit of the currency.
Decision: keep the names, so the schema and backup layout do not change again. A later ticket can
rename them in a migration if that is wanted.

## Order of checks on return-add

Previously the amount was checked before the line was looked up. The amount now has to be read in
the line's currency, so the line is looked up first. A return with a bad amount on a line that does
not exist is now `not_found`, not `invalid_input`.

## min_total and max_total

`"1"` is now accepted (no decimals), as the ticket says. An existing test that expected `"1"` to be
refused was changed to use `"1.0"`, which is still refused.

## Gift totals: order of people

`gift-year` sorted people by their formatted total as text. That puts `"100.00"` before `"99.00"`.
Decision: sort by the numeric amount. For USD this can change the order in that case; it is a fix
of a bug, not a change of a rule that worked.

## Checks run

- The unit tests (`npm test`) and the type check (`tsc --noEmit`) pass.
- `./bin/engine migrate` was run on the database for this folder; 0001 to 0008 applied.
- Migration 0008 was checked on pre-change rows in a scratch schema, then removed. The check covered
  yen, dinar and dollar lines, returns and split parts, and the refusal of a yen amount that is not
  whole.
- The engine was run from the command line for yen and dinar purchases, splits, returns, totals,
  counts, searches, backup, and both receipt readers.
