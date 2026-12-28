The ticket is done and committed to `main`. Every amount the engine reads or prints now uses its currency's own decimals, and `currency-info` is added. All 124 tests pass.

I also filled a database with the previous version of the engine and upgraded it. Whole amounts kept their value, and a backup made by the old version restored to exactly the same purchases.

- **Stored amounts:** a new migration, `0008`, converts what is already in the database the first time `migrate` runs. Backups in the old formats are converted the same way when restored.
- **Backups:** the format is now version 3, so an older engine can't read new backups.
- **Existing tests:** I changed the ones that expected the old behaviour, such as `"0.00"` in yen, `min_total` `"5"` being refused, and the old backup format.

The ticket left four points open. My decisions are in `QUESTIONS.md`:

1. **Yen or won amounts stored with a fraction**, such as `"1200.50"`, can't keep their exact value without decimals. They become whole numbers, and shares still add up to their line. The old amount stays in the database, but no command prints it.
2. **Old dinar shares are not divided again:** `"3.34"` becomes `"3.340"`. How a return is spread over shares is worked out fresh each time, so a person's total after an old return can differ by a few thousandths of a dinar from before.
3. **Receipts already waiting for a reader** may still be written with two decimals. New ones must follow the new rules.
4. **Unknown lines:** `return-add` or `line-split` on a line that doesn't exist gives `not_found` if the amount would be valid in some currency. For example, `"12.500"` used to give `invalid_input` there.

I updated the decision records too, and renamed record 0002 because money is no longer always in cents.