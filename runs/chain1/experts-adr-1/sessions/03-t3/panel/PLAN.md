# Plan: T3, returns and duplicates

1. **Schema (new `002_*.sql`; leave `001` alone).**
   - `returns`: id, `seq` identity, indexed `line_id` FK, `cents > 0`, date, created time.
   - `return_splits`: return, share, cents, leftover cents, reason, plus paired retired time and reason.
   - `duplicate_cases`: unique purchase, original, matching reason, flagged time, resolution (`kept`/`removed`) and its time.
   - `purchases`: paired `removed_at` and removal reason.
   - All ids and times come from the injected id source and clock (ADR 0007), never SQL `now()`.

2. **Split rule (pure function in `core/returns.ts`, any number of shares).**
   - Take returns one at a time, in order added. Floor each proportion using original share amounts (`bigint`), then give leftover cents from the first share.
   - A share never goes below zero; excess passes to the next. Anything the shares cannot absorb comes off unassigned, including when shares sum to zero.
   - Store each placement and why (ADR 0006). `line-assign` retires the old split rows and writes new ones for the new shares, in the same transaction.

3. **Matching (pure function in `core/duplicates.ts`).** Fetch non-removed candidates by date and currency. Compare `trim().toLowerCase()` merchants and gross totals in TypeScript. Pick the lowest `seq`.

4. **Store (Postgres and memory).**
   - Removed purchases are invisible to `getPurchase`, `listPurchases`, `lockLine`, totals and matching. Keep all their rows.
   - `return-add` and `line-assign`: lock the purchase `FOR SHARE`, check removal, then lock the line `FOR UPDATE`. Read returns in a later statement.
   - `addPurchase`: take one global advisory lock (not the migration's) before matching; hold it to commit.
   - Reads see one snapshot (`REPEATABLE READ` or a single statement).

5. **Commands (register in `cli/commands.ts`).**
   - `return-add`: validate format, then line existence, then cap. Reuse `parseAmount`, `asDate`, `formatAmount`.
   - `duplicate-resolve`: validate all input first (`keep` must be a real boolean). Lock the purchase `FOR UPDATE`, then check the case is open. Removed or otherwise closed gives `conflict`; never-issued or unstorable ids give `not_found`.
   - `showLine`/`showPurchase` add `returned` and `duplicate_of` everywhere.
   - `totals`: subtract stored splits from shares; unassigned is net total minus net shares.

6. **Backfill in `migrate`.** Flag existing purchases in `seq` order with the same matcher, only when applying `002`, in its transaction. The CLI passes the function (and clock/ids) into `storage/migrate.ts`; update test helpers too.

7. **Docs.** Overwrite ADR 0011 (no amendment note, ADR 0010): unassigned is net of returns; shares stay gross. README: new commands, both rules, and that removed data remains in the database.

8. **Tests.**
   - Multi-share splits, including two 0.01 returns over 0.01 + 0.01.
   - Real Postgres: parallel returns, parallel identical adds, competing resolves, resolve versus return, populated upgrade with `migrate` run twice.
   - CLI output and errors, same receipt read twice.
   - Update exact-output assertions. Give duplicate tests unique merchants.

## Easily got wrong
- Gross values (`total`, `amount`, `shares`, duplicate matching) never change with returns.
- "Earliest" means order added, not purchase date; `duplicate-list` uses that order.
- `keep:true` shows `null` but preserves the case history.
- Return dates never restrict anything.
- Ignore caller or receipt-supplied `returned` and `duplicate_of`.
- Never use merchant text as a `LIKE` or regex pattern.
- Open cases still count in totals.
- An original can't currently be removed, so don't build re-pointing; comment that assumption.
