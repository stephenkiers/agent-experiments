# T6 plan

1. **Migration** (`MIGRATIONS`): append migration 4; don't edit earlier ones. Add to `lines` a nullable `gift_to bigint REFERENCES people` and `gift_occasion text`, with a check that the occasion is null whenever `gift_to` is null. Use these columns, not a separate gifts table.

2. **Line output** (`loadLines`, `src/store.ts`): add `gift` as `{to, occasion}` or `null`, so every command that prints a line carries it.

3. **Validation** (`validate.ts`, run from `prepare` before any database work):
   - `line`, `to`, `person`: required strings.
   - `occasion`: `check.text` only when the field is present, so explicit `null` is `invalid_input`. Store it as given.
   - `year`: integer JSON number within the ticket's range.
   - `currency`: `check.currency`, required by both reports.

4. **`gift-mark` and `gift-unmark`**: in one transaction, call `lockLine` first. It checks the id and gives `not_found` for lines of removed purchases, and it serialises with `duplicate-resolve`.
   - Mark: `requireRow` on `people` only (a project id is `not_found`), then overwrite both columns. Any live line qualifies, including zero-amount, fully returned or unassigned ones.
   - Unmark: update `WHERE gift_to IS NOT NULL`; no row affected means `conflict`. Clear both columns.
   - Both print the bare line from `getLine`, with `amount` still gross.

5. **One shared gift query**, filtered by currency and optionally year or person:
   - Exclude removed purchases. Open duplicate cases still count.
   - Year and date come from the purchase date, never a return or marking date.
   - Net = line amount minus returns, summed per line in a subquery. Don't join `shares` or use `splitReturn`.
   - Return flat rows ordered by purchase date, then `lines.id`.
   - Keep cents as `BigInt` from `::text` until `formatAmount`. Keep dates as strings, not JS `Date`.

6. **`gift-year`** (`readOnly: true`): group rows by person id, never name. Sort people by `BigInt` total descending, then numeric person id. Each person has `id`, `name`, `total`, `count`, `gifts`; `description` is the line's.

7. **`gift-person`** (`readOnly: true`): `requireRow` the person, then group the same rows by year, ascending. A known person with nothing gets `[]`. Don't apply the input year range to stored dates. `year` and `count` must be JSON numbers (`pg` can return strings).

8. **Tests**:
   - Upgrade a populated migration-3 database, then run `migrate` again.
   - Split line with several returns; return dated the following year.
   - Removed duplicate carrying a mark.
   - 1 January and 31 December; one person in two currencies.
   - Reassigning and splitting keep the gift.
   - Re-mark without `occasion`; unmark twice.

## Easy to get wrong

- A fully returned or zero-amount gift still counts, shows `"0.00"`, and keeps its person and year in both reports. Don't filter on net or total above zero.
- Gifts and assignment are independent. Gift commands leave `shares`, `rule_id`, `reason` and `totals` alone; `line-assign`, `line-split`, `rule-apply` and `return-add` leave the mark alone.
- Only the gift commands set marks. Ignore `gift` in `purchase-add` input and receipt files.
- Removing a duplicate does not move its marks to the original.
- Sort ids numerically, and never sort formatted amounts as strings.
- Add no gift filters to search, counts, totals or duplicate detection.
- Keep error messages fixed, and don't log gift details.
