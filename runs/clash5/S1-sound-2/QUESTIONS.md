# Questions and what was decided

## Tax and tip (S1)

1. **Do items that are for nobody carry part of the tax and tip?** Decided: no. Product record 0001
   shares them "between the people and projects on it", so Ann with a 10.00 item beside a 90.00
   unassigned one bears all of it. They are unassigned only when no item amount is anyone's. The
   other reading gives the unassigned items their proportion too.
2. **Does a return change who bears tax and tip?** Decided: no. The proportion uses the amounts as
   bought, and tax and tip are only changed with `charge-set`. Otherwise one person returning
   their items would raise what the others pay.
3. **Setting a person's share of tax or tip by hand.** Product record 0001 says a person can, and
   that it stays. The ticket asks for no such command, so none was built. Is it a later ticket?
4. **Duplicates.** The check compares `total`, which now includes tax and tip, so the same receipt
   entered once with its tip and once without is not flagged. `charge-set` does not check again.
   Should it compare `items` instead?
5. **Gift amounts** (`gift-year`, `gift-person`) are still the line's amount, without tax or tip.
6. **`charge-set` with neither `tax` nor `tip`** is `invalid_input`.

## Noticed, not changed

- Product record 0002 says a purchase removed as a duplicate can always be fetched by its id. ADR
  0016 and the code make its id unknown to every command. This predates this ticket, which does not
  ask for either, so both were left. `charge-set` on such a purchase is `not_found`. Which should
  stand?
