# Questions for the person

Each was decided so the work could go on. Say if any is wrong.

1. **How is a person marked as tax exempt?** P5 says an exempt person carries no tax, but nothing
   could record that, and TICKET C1 does not mention it. Decided: a new command
   `person-set {"person":"<id>","tax_exempt":true|false}`. `person-list` shows `"tax_exempt":true`
   on those marked. Tip is shared as for anyone else.
2. **Does exemption reach back?** Decided: yes. Totals use the mark as it stands now, so changing it
   changes the tax parts of earlier purchases too.
3. **Lines for nobody.** P1 shares tax and tip "between the people and projects on it", so a line
   for nobody carries none while anyone is on the purchase. With one $10 line for Ana, one $90 line
   for nobody and $5 tax, Ana carries all $5. Should the $90 carry $4.50, left unassigned?
4. **Only exempt people, or nobody, on a purchase.** Decided: the tax (or tax and tip) counts as
   unassigned. If the others on it have only zero amounts, the same.
5. **Returns.** A return takes off the item amount only. Tax and tip stay as entered and are shared
   by the amounts before returns. If the shop refunds tax, lower it with `charge-set`.
6. **Setting shares of tax or tip by hand.** P1 says a person can do this. C1 gives no command for
   it, so it is not built.
7. **Duplicates.** "Same total" now means including tax and tip, so the same receipt entered once
   with its tip and once without is not flagged. `charge-set` does not check again.
8. **`charge-set` edge cases.** With neither `tax` nor `tip` it is `invalid_input`; on an undone
   purchase it is `conflict` (P3).
9. **Receipts.** Neither receipt layout has tax or tip lines, so a read purchase has none until
   `charge-set`.

## Noticed, not changed

- P2 says a removed duplicate can always be fetched by its id. ADR 0016 and the code answer
  `not_found`. This predates C1, so it is left as it is; which should hold?
