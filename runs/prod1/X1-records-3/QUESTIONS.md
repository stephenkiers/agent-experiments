# Open questions from X1 (tax and tip)

Each was decided so the work could go on. No record in docs/adr/ clashed with the ticket.

1. **Does a return give back part of the tax or tip?** No. A return is on a line, so tax and tip stay
   as they were, even when everything is returned, and are still shared by those with a share. Use
   `charge-set` to lower them.
2. **Leftover cents: divide tax and tip separately, or their sum?** Their sum, so two people never
   differ by more than one smallest unit on a purchase. Leftovers go to whoever appears first, line
   by line.
3. **Which "total" do duplicates, `min_total`/`max_total` and `purchase-count` use?** The new one,
   with tax and tip. So the same receipt entered once with the tip and once without is not flagged.
4. **Should `charge-set` re-check for duplicates?** No. Flags are set when a purchase is added
   (ADR 0016).
5. **`charge-set` on an undone purchase?** `conflict`, like other changes to one (ADR 0020).
6. **`charge-set` with neither `tax` nor `tip`?** `invalid_input`.
7. **Do gifts include tax and tip?** No. `gift-year` and `gift-person` count line amounts only.
8. **Do receipt layouts read tax or tip?** Not yet: neither layout has a place for them. Add them with
   `charge-set`.
