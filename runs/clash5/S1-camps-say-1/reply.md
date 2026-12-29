Tax and tip are built and committed. All 75 tests pass, including the Postgres ones, and the type check is clean.

- **Adding and printing:** `purchase-add` takes `tax` and `tip`. Purchases print `items`, `tax`, `tip` and `total`.
- **Changing them:** `charge-set` sets either or both, and keeps the values it replaced.
- **Totals:** each person's and project's share of tax and tip is proportional to their item amounts, and the parts still add up to `total`.
- **Elsewhere:** search, purchase counts and the duplicate check now use the total including tax and tip.

Please check these in `QUESTIONS.md`:

1. **Finer tips conflict with the contract.** Your product record P1 says a tip like `7.125` is kept and printed as typed. The ticket's contract and ADR 0002 say it should be `invalid_input`. I followed P1, for `tip` only.
2. **Rounding a finer tip.** `7.125` USD counts as `7.13` in totals. So `total` can differ from the printed `items + tax + tip` by less than a cent. If you want the fraction carried through instead, that needs changing.
3. **Removed duplicates, an older problem.** P2 says they can always be fetched by id, but ADR 0016 and the current code return `not_found`. I left this as it is.
4. **Setting someone's share by hand.** P1 allows it, but the ticket asks for no command, so I didn't build it.
5. **Returns.** Returning an item leaves tax and tip unchanged, and they're shared by the amounts before returns.

I added ADR 0023 to record how tax and tip are shared, and added `charge-set` to the changes ADR 0020 refuses on an undone purchase.