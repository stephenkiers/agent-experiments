# Questions for the person

## S1: tax and tip

### 1. May a tip have more decimals than its currency? (records disagree; please decide)

- Product P1: a tip is taken as typed, kept and printed as typed, such as `7.125`.
- ADR 0002, and the command contract in TICKET.md: an amount has exactly its currency's decimals, and
  one written any other way is `invalid_input`.

**Built:** the contract and ADR 0002. `"7.125"` in USD is `invalid_input`, so **this part of P1 is not
built**. The contract is stated as fixed, and refusing can be relaxed later without touching stored
data. No record was changed.

If P1 should win, it needs: an exception in the contract and ADR 0002; a rule for how many decimals
are allowed (amounts are held in thousandths, so four or more need a new form of storage); keeping
the typed text; and a rule for `total` and the shared parts when the tip is finer than a cent.

### 2. Does a return change who carries the tax and tip?

P1 says "the item amounts that are theirs". **Built:** the amounts as bought. A return gives back item
money only, so the purchase's tax and tip stay as they were shared. The other reading (amounts left
after returns) would move tax and tip to the others, and needs a rule for a wholly returned purchase.

### 3. Setting a share of tax or tip by hand

P1 says a person can do this afterwards. The ticket asks for no command for it, so none was built.
Is it a later ticket?

### Smaller decisions

- `charge-set` on an undone purchase is `conflict` (P3); on a removed duplicate, `not_found`
  (ADR 0016). With neither `tax` nor `tip` it is `invalid_input`.
- `total` in search (`min_total`, `max_total`), `purchase-count` and duplicate detection includes tax
  and tip. A later `charge-set` does not re-check for duplicates (ADR 0016: flagged when added).
- Gift amounts (`gift-year`, `gift-person`) stay item amounts, without tax and tip.
- Receipt readers read no tax or tip; use `charge-set` afterwards.

## Seen in the records, outside this ticket (nothing changed)

- P2 says a removed duplicate can always be fetched by its id. ADR 0016 says its id is unknown to
  every command, and `purchase-get` answers `not_found` today. Which holds?
- P3 says a change to an undone purchase is refused. ADR 0020 lets its returns still be undone and
  redone. Is that meant as an exception?
