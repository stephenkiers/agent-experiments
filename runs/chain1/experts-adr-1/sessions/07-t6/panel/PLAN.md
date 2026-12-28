# Plan: T6 gifts

1. **Migration.** Add a new `005_*.sql` with a gift-marks table: line, person (foreign key to `people`), nullable occasion, `created_at`, `retired_at`, `retired_reason`. Add a unique index on `line_id` where `retired_at IS NULL`. Leave earlier migrations alone.

2. **Stores.** Add `gift: {to, occasion} | null` to `StoredLine`. Load it in `withShares` in `postgres.ts` and `memory.ts`, using one query for all line ids. Add `setGift(lineId, gift | null, at, reason)` and `giftHistory(lineId)` (for tests) to `Tx` and both stores, with the SQL in `postgres-gifts.ts`. Retire rows; never delete them or edit their values.

3. **Output.** Print `gift` only through `showLine`, so every command that prints lines includes it.

4. **Marking, in `core/gifts.ts`.**
   - Validate every field before any lookup: `asId` for ids; `asText` for `occasion` when present. Explicit `null` is `invalid_input`.
   - In one `store.write`: `tx.lockLine` first, then check the person (`gift-mark`), then write, then re-read the line.
   - An identical re-mark writes nothing. A changed mark retires the old row ("marked again") and inserts a new one. Unmarking retires with "unmarked".
   - Test `isStorable` before querying ids, so hostile ids give `not_found`.

5. **Reports.**
   - Each runs inside one `store.read`, over `listPurchases(currency)`, which already excludes removed duplicates. Add no gift-specific report query.
   - Write one function yielding flat entries (person, year, purchase, line, date, description, net cents, occasion); both reports group its output.
   - `gift-year` groups by person id, starting from `listNamed("person")`, then stable-sorts by `bigint` total, descending.
   - `gift-person` returns `not_found` for an unknown person and `[]` for a known person with no gifts.
   - Validate `currency` with `asCurrency`, and `year` as described in the ticket, rejecting strings.

6. **Commands.** Register all four in `src/cli/commands.ts`. Use fixed error messages that echo no names, ids or occasions. Add no logging of gift data, and no access control.

7. **Tests,** in memory and on Postgres:
   - exact JSON through `./bin/engine`;
   - upgrade from a populated `004` database, then `migrate` again;
   - failed commands change nothing;
   - concurrent marks leave one active row;
   - history and retirement reasons;
   - assign, split, rules and returns leave the mark alone;
   - removed duplicates.

   Add `gift: null` to existing whole-line assertions.

8. **README.** Document the commands, that returns reduce the purchase year's gift, and that removing a duplicate drops its mark from reports. No new ADR.

## Easy to get wrong

- A fully returned gift stays listed at `"0.00"` and counts.
- Subtract all returns on the line, whatever their date or who bore them.
- The 1900–2999 limit applies only to the `year` argument. `gift-person` still lists purchase years outside it. Take years from the date string, not a `Date`.
- Gift order is date, purchase order added, then line position. Mark time never matters.
- People ties follow the order people were added, not their first gift.
- `listForMatching` must not read the new table: migration 003 runs it before the table exists.
- Removing a duplicate neither retires its mark nor moves it to the original. Marking or unmarking a removed line is `not_found`.
- A flagged but unresolved or kept duplicate still counts.
- Ignore `gift` in `purchase-add` input.
