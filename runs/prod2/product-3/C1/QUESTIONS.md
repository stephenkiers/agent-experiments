# Questions from C1 (tax and tip)

## For the person to decide

1. **Setting a share of tax or tip by hand (P1).** P1 says a person can set any such share by hand
   afterwards. C1 gives no command for it, so none was built. Should a later ticket add one?
2. **People who pay no tax (P5).** Nothing records that a person is exempt, and C1 does not ask for
   it, so tax is shared among everyone on the bill. Until exemption is built, P5 is not met.
3. **A removed duplicate (P2 against ADR 0016).** Found while reading, not changed by C1: P2 says a
   purchase removed as a duplicate can always be fetched by its id. ADR 0016 and the code answer
   `not_found`, and `charge-set` does the same. Which is meant?

## Decided, change if wrong

- **Returns.** A return gives back the item amount only. The tax and tip stay on the bill, shared by
  what each had bought, so returning an item does not move its tax onto other people.
- **Items that come to nothing.** Tax or tip on a bill whose items are all zero is unassigned.
- **Duplicates, search and counts** use the new `total`, with tax and tip. So the same items entered
  once with a tip and once without are not flagged as duplicates. `charge-set` flags nothing anew
  and clears no flag.
- **Gifts.** A gift's amount stays the line's amount less returns, without tax or tip.
- **`charge-set` with neither `tax` nor `tip`** is `invalid_input`.
- **`charge-set` on an undone purchase** is `conflict` (P3).
- **Receipts** carry no tax or tip; add them afterwards with `charge-set`.
