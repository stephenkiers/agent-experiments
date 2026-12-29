# Questions for you

Nobody could answer during the work, so each has what was decided. The first two are records that
disagree. No record was changed for them.

## 1. A finer tip: product record P1 against ADR 0002 and the command contract

P1 says a tip such as `7.125` is taken, kept and printed as typed. ADR 0002 says an amount is read
and printed with exactly its currency's decimals, and the ticket's contract says any other way of
writing one is `invalid_input`.

**Decided:** P1 is followed, for `tip` only, because it is your specific decision about tips. A tip
may have more decimals than its currency, any number of them, but not fewer. `tax` and every other
amount stay strict. If the contract should win, `parseTip` in `src/core/charges.ts` is the place.

**Also decided:** the money counted is the tip to the currency's smallest unit, halves going up
(`7.125` USD counts as `7.13`). So `total`, the totals and the shares keep the currency's decimals,
but with a finer tip `total` differs from `items + tax + tip` as printed by less than one unit.
The other choice is to carry the fraction of a cent into `total` and the totals.

## 2. Removed duplicates: product record P2 against ADR 0016

P2 says a purchase removed as a duplicate can always be fetched by its id and says it is a
duplicate. ADR 0016 says its id is unknown to every command, and `purchase-get` answers
`not_found` today.

**Decided:** this ticket does not touch it, so it is left as it is; `charge-set` answers
`not_found` for a removed purchase too. P2 is not met and needs its own piece of work.

## 3. Setting a person's share of tax or tip by hand

P1 says a person can do this. The ticket asks for no command for it.

**Decided:** not built. Only the proportional sharing is.

## 4. Returns

Does returning an item move tax and tip?

**Decided:** no. They are shared by the line amounts before returns, and stay in the totals in full.

## 5. Smaller choices

- When all line amounts are zero, tax and tip are counted as `unassigned`.
- `charge-set` with neither `tax` nor `tip` is `invalid_input`.
- `charge-set` on an undone purchase is `conflict` (P3).
- The duplicate check compares totals with tax and tip, so the same bill entered once with a tip and
  once without is not flagged. `charge-set` does not check again (ADR 0016: flagged when added).
- Gift amounts are item amounts, without tax or tip.
