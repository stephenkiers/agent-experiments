# T9 plan

**Decided:** old `JPY`/`KRW` fractions (such as `12.50`) are kept, and `migrate` does not fail on them. They, including sums, print with exactly two decimals. Whole values print with none.

1. **`money.ts`:** add `decimalsOf(currency)` (`Map`, default 2) and derive the smallest unit from it: 1000, 10 or 1 thousandths. `parseAmount` and `formatAmount` require a currency and convert to and from stored thousandths. Keep patterns anchored, ASCII-only, with at most 12 integer digits and leading zeros allowed; 0 decimals means no dot.

2. **Migration 7:** in the existing migrate transaction, lock `purchases`, `lines`, `shares` and `returns` in `EXCLUSIVE` mode, then multiply the three amount columns by 10. Check that column and arithmetic types can hold the larger values. It must run only once. Note in the release notes that old processes must be stopped first.

3. **Splitting:** `allocate` and `splitReturn` (used by `line-split` and `totals`) work in the currency's smallest unit. Any sub-unit remainder goes to the first part that can take it.

4. **Store and output:** pass each purchase's currency through `loadLines` and every formatter, including zero sums. Compare and add stored integers. Replace `totalCents` and any other re-parsing of printed strings (`countPurchases`, `passes`).

5. **`return-add`, `line-split` by amount:**
   - Before the database, require a string with 0, 2 or 3 decimals, and keep rejecting a zero return.
   - Find and lock the line (`not_found`).
   - Parse with its purchase's currency (`invalid_input`), ignoring any input `currency`.
   - Only then check the undone-purchase `conflict`, split targets, sums and return room. This means splitting `lockLine` or giving it a callback.

6. **Search bounds:** give `min_total`/`max_total` their own parser (0, 2 or 3 decimals) producing thousandths.

7. **Receipts:** both readers use the header currency. In `columns`, validate it before items and `TOTAL`; keep `TOTAL`'s unlimited length. Errors name only the field or item number. Waiting receipts get the new rules on `receipt-retry`: now-invalid ones are reported `failed` and deleted, as today. There is no legacy parser.

8. **Backups:** accept schema 6 as well as the new one. For 6, verify the checksum as written, validate amounts, then multiply by 10 once. Run the share-sum and return-limit checks on converted values. Bad data is `invalid_input`, never `internal`.

9. **`currency-info`:** validate with `check.currency` and answer from `decimalsOf`.

10. **Tests:** upgrade a schema 6 database containing `USD`, `KWD`, whole and fractional `JPY`, with shares and returns. Run `migrate` twice, restore a schema 6 backup, and compare outputs. Cover all three scales and zeros. Existing `USD` expectations must not change.

## Easy to get wrong

- **Fully returning old fractional shares:** `100.00 JPY` split `33.34/33.33/33.33` has only 99 yen of whole-unit room. `splitReturn` must hand out partial units, capped by each share's room, so returning `"100"` places all of it.
- A `12.50 JPY` line cannot be fully returned (`0.50` remains) or split by amount. Accept this; don't allow fractional input. Other split methods still work.
- `USD` steps by 10 thousandths, not 1.
- `"12.5"` and `"12.500"` in `USD` must still be `invalid_input`, even on an undone purchase.
- Never round or re-split stored values.
