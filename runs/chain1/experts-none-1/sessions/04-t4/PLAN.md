## Plan

**Decided:** filter in JavaScript over the existing `loadPurchases` result, not in SQL. This means no `WHERE` builder, SQL paging, database aggregation, collation or migration. Loading every purchase on each call is acceptable.

1. **Parse in `src/validate.ts`.** Write one filter parser for both commands. Only `purchase-search` also parses `offset` and `limit`; `purchase-count` ignores them, even if malformed.
   - A field is absent only if `undefined`. `null` or a wrong type is `invalid_input`.
   - `text`: any well-formed string except `""`. Reject NUL and lone surrogates (`!isWellFormed()`). Don't trim.
   - `from`/`to`: `check.date`. `currency`: `check.currency`. `min_total`/`max_total`: `parseAmount`, unchanged.
   - `unassigned`: boolean only.
   - `person`/`project`: must be strings here; existence is checked in step 2.
   - `offset`/`limit`: JSON numbers passing `Number.isInteger`, at least 0 and 1 respectively. `1e300` is valid; `1e400` (`Infinity`) is not.

2. **Add `searchPurchases` and `countPurchases` in `src/store.ts`,** over one shared internal find function.
   - First check each given `person`/`project` with `requireRow`/`knownForm` and its own `PARTIES` entry, even if nothing else could match.
   - Then filter `loadPurchases` output with one predicate, ANDing all filters. Keep its order and return matching purchases whole.
   - `text`, `person`, `project` and `unassigned` are tested independently, so different lines may satisfy them.
   - Compare text with `fold(field).includes(fold(text))`, separately for merchant and each description. `fold` is `s.toLowerCase().replaceAll("ς", "σ")`. Do no other normalization.
   - A line is "for nobody" when it has no share rows at all.
   - Total bounds use the whole purchase's total, in `bigint` cents, regardless of currency.

3. **Search:** apply `slice` for `offset`, then `limit`, after all filtering.

4. **Count:** sum the found purchases' line cents per currency as `bigint`, format with `formatAmount`, and sort currencies A to Z.

5. **Register both commands in `src/commands.ts`** as `readOnly: true`, for one consistent snapshot. All format validation happens in `prepare`, so `invalid_input` beats `not_found`. Error messages are fixed and don't echo input.

6. **Test** at the end of `test/commands.test.ts` or in a separate schema, since existing tests share state. Cover:
   - search/count agreement for each filter and a combination
   - several matching lines, and mixed assigned/unassigned lines
   - literal `%`, `_`, `\`; `É`/`é`; Greek sigma; `" "` versus `""`
   - unknown, malformed and wrong-kind ids; `null`; `"false"`
   - `invalid_input` over `not_found`
   - paging across same-date purchases; huge `offset`
   - empty count; count with malformed `limit`
   - bare `purchase-search` equals `purchase-list`

7. Run `npm test` and `npx tsc --noEmit`.

## Easy to get wrong

- Don't use `check.text` (rejects whitespace) or `check.target` (rejects `person` with `project`).
- `unassigned: false` and `offset: 0` are real values, so never test by truthiness.
- A `0.00` line with a share is still assigned.
- Reversed ranges, unused currencies and past-the-end offsets give empty results, not errors.
- A currency summing to zero still appears as `"0.00"`.
- Sums may exceed the 12-digit input limit and must still print.
- `count` counts purchases, not lines.
