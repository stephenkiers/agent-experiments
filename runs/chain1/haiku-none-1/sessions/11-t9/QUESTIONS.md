# Questions and decisions (T9: decimals per currency)

Nobody was available to answer during this work, so these are the choices I made. Each can be
reversed; the notes say what would change.

## 1. How amounts are stored

The ticket says amounts stored before the change keep their value, but a yen amount stored in
hundredths (for example 12.50 yen) cannot be kept exactly if storage moves to the currency's own
unit.

Decision: amounts are stored as thousandths of the currency's unit for every currency (the
largest decimal count is 3, so nothing is ever rounded at storage). Only the written and printed
form depends on the currency. Rounding for `share`, `percent` and `quantity` splits happens in the
currency's smallest unit (1 yen, 0.001 dinar, 0.01 dollar), as the ticket asks.

- A database made before T9 is converted once by `migrate`: every stored amount (lines, shares and
  returns) is multiplied by 10. A table `engine_meta` records `amount_scale = 3`, so running
  `migrate` again changes nothing. A database with stored lines but no marker is treated as
  pre-T9.
- Commands refuse to run on a database that has no marker (`not_migrated`), so a pre-T9 database
  cannot be read at the wrong scale.

## 2. Backups

Backup format version is now 2, holding amounts in thousandths. Version 1 files (hundredths, as
written before T9) are still restored, and their amounts are multiplied by 10 on the way in. Any
other version is still `invalid_input`.

## 3. Existing tests

Two existing tests wrote yen amounts with two decimals ("5.00" JPY in `rules.test.ts`, and a JPY
return purchase in `undo.test.ts`). Under the ticket those are `invalid_input`, so I changed them
to USD. The tests are about rules and undo, not currency, so their intent is unchanged.

## 4. Things I noticed and did not change

- `gift-year` and `gift-person` (`giftRows` in `src/engine.ts`) do not leave out gifts on undone
  purchases, and they subtract returns that were undone. That is how T6/T7 left them. It is not
  part of T9, so I left it. Changing it would be a separate ticket.
- `currency-info` does not need the schema to be migrated, but like every run it still needs
  `DATABASE_URL` set, because the engine opens the connection before it reads the command.

## 5. Other choices

- A receipt in the `plain` layout is read with the decimals of its header currency, so an item
  with the wrong decimals fails on that item line. A receipt with an unknown currency still fails
  with `invalid_input`, as before.
- `min_total` and `max_total` accept 0, 2 or 3 decimals, and are compared as plain numbers across
  currencies, as the ticket says. A bound such as "1000.0" is `invalid_input`.
