# T4 plan: search and count

1. **`src/core`, amounts and totals.** Give `parseAmount` a maximum parameter, leaving line input capped as now. Extract `purchaseTotal(purchase)` in bigint cents, and use it in `showPurchase`, the total bounds and the count. Export `showPurchase`.

2. **New `src/core/search.ts`, parsing.** Parse into a typed `PurchaseFilter`. Only an absent field (`=== undefined`) means "no filter"; `null` or a wrong type is `invalid_input`.
   - `text`: non-empty string, at most `MAX_TEXT`, passing `isStorable`. Don't use `asText`, because `" "` is a valid search. Don't trim or normalize.
   - `from`, `to`: `asDate`, passing the field name for its message.
   - `currency`: `asCurrency`.
   - `min_total`, `max_total`: two-decimal amounts, at most `MAX_LINE_CENTS * MAX_LINES` (`999999999990.00`). Above that is `invalid_input`.
   - `person`, `project`: strings. `unassigned`: a real boolean.

3. **Same file, one `findPurchases` for both commands.** Check all formats first. Then, in one `store.read`, run `requireTarget` for each given person or project and load with `tx.listPurchases(currency?)`. An unknown id, including `""`, is `not_found`, even with no purchases.

4. **Matching, in core only.** One predicate per field, combined with AND. No new SQL, `Store` or schema changes.
   - `text`: fold both sides with `s.toLowerCase().replaceAll("ς", "σ")`, then `includes`, on the merchant and each description separately.
   - Dates: compare the `YYYY-MM-DD` strings.
   - Totals: compare bigint cents, across currencies if none is given.
   - `person`, `project`: loop over `TARGET_KINDS`. Don't use `asTarget`, which rejects both together.
   - "For nobody": a named function testing `shares.length === 0`, including on `0.00` lines.

5. **`purchase-search`.** Also validate `offset` (integer ≥ 0) and `limit` (integer ≥ 1), with no maximum, before the read. Slice after filtering, then map through `showPurchase`.

6. **`purchase-count`.** Ignore `offset` and `limit`, even malformed ones. Sum each found purchase's whole total per currency in bigint; sort by currency code.

7. **Register both commands.** Error messages are fixed text, echoing no search text or ids.

8. **Tests.** In core with `memoryStore`, plus Postgres coverage and a CLI smoke test:
   - each filter, and combinations where one excludes a `text` match
   - literal `%`, `_`, `\`; `ÉCLAIR`; `Σ` against `ΟΔΟΣ`, and `ΟΔΟΣ` against `ΟΔΟΣΤΡΩΜΑ`
   - inclusive date and total edges; a total above `999999999.99`
   - reassigned (retired) shares
   - same-date ties added out of date order; `offset` 1 with `limit` 2; offset past the end
   - count equals unpaged search length

9. **`README.md`.** Add both commands and the total-bound and search-text limits.

## Easily got wrong

- Different lines of one purchase may satisfy `text`, `person`, `project` and `unassigned`.
- Results contain whole purchases with all their lines, not only matching ones.
- Truthiness checks would drop `unassigned: false` and `offset: 0`.
- `from > to`, `min_total > max_total` or an unused currency finds nothing and is not an error.
- Loading every purchase on each run is accepted. So is paging drift between runs; add no cursors.
