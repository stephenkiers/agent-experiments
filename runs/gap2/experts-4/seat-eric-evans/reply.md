1. **Who paid?** The model knows who an item is *for* but not who *bought* it or from which account, so the household can't answer "who owes whom?", record a repayment or settle up. Shared-expense tools treat payer and beneficiary as separate concepts, and I'd settle that language before more is built on "person".

2. **Receipts don't only add up items.** Tax, tips, delivery fees, coupons, loyalty discounts and bottle deposits have no name in the model, and unsigned amounts can't express a discount, so `total` won't match what was actually charged. Decide whether these are spread across the lines or are a kind of line of their own.

3. **Mistakes can't be corrected.** A wrong date, amount, merchant or missing line means undoing the purchase and typing it again, which loses its splits, gift marks and returns. People expect to amend a purchase and keep its identity.

4. **"What did we spend on groceries this month?"** There are no categories or budgets, and `totals` has no date range. A project is being asked to stand in for a category, but a line can't be both "Kitchen" and "food".

5. **A return is usually of a particular thing.** If Ana's one of three shared items goes back, the refund is taken proportionally from everyone, and you can't say which unit or whose share it was. A fully returned gift also still appears, and is counted, as a gift of `"0.00"`.

6. **The duplicate rule will be wrong in both directions.** Two identical coffees on one day are flagged, while the same receipt typed as "Corner Mkt" or dated a day off slips through. `keep:false` also discards the newer entry for good, even if it's the better one, and it isn't said what happens to flags or returns when the original is undone.

7. **One "person" is doing two jobs.** A household member who shares costs and a gift recipient such as a grandparent or a friend are different concepts, yet every recipient will show up in `totals`. People and projects also can't be renamed, retired or merged when "Ana" gets entered twice.

8. **Gifts need to stay secret.** In a shared household tool, Ana can see her own present through `gift-year`, search or `purchase-list`. Ask who is allowed to see what, and who is using it.

9. **Rules are too blunt for real receipts.** "tea" matches "steak", receipts print things like "OATMLK 1L", and a rule can't depend on the merchant, split a line, or be reordered. A bad `rule-apply` can't be reversed as a batch, because undoing the rule leaves its assignments in place.

10. **The receipt itself is evidence.** For warranties, returns, taxes and disputes, people go back to the original, but after a successful read neither its text nor its image is kept. A failed retry even drops the only stored copy, and a waiting receipt can't be cancelled.

11. **Foreign purchases don't come home.** A trip paid in yen is charged to the card in the household's own currency, but there is nowhere to record that charged amount or a rate. The household never gets one figure for what it spent.

12. **Much spending has no receipt and repeats.** Rent, utilities, subscriptions and online orders are normally imported from bank or card statements or scheduled as recurring, then matched against receipts so they aren't counted twice. A CSV export for spreadsheets or tax time is also missing, since `backup` is only readable by the engine.