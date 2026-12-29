# Questions from C1: tax and tip

- **Setting a person's share of tax or tip by hand.** P1 says a person can do this afterwards. The
  ticket asks for no command for it, so none was built; `charge-set` sets only the purchase's
  amounts. Should a later ticket add it?
- **A person who pays no tax (P5).** Nothing yet records that a person is exempt, and the ticket
  does not ask for it, so tax is shared among everyone on the bill. Tax and tip are divided
  separately so that an exemption can be added.
- **Returns.** Does a return give back tax or tip? Decided: no. They stay as entered, shared by the
  item amounts before returns, so one person's return moves nothing onto others. `charge-set` can
  lower the tax if the shop refunded some, but that lowers everyone's part.
- **Duplicates, search and count** use `total`, so they now include tax and tip. A purchase entered
  once with a tip and once without is therefore not flagged. `charge-set` does not look for
  duplicates again. Is that right?
- **Gifts.** `gift-year` and `gift-person` still count the line amount only, without tax or tip.
- **Items that add up to zero** give no proportion, so their tax and tip are unassigned.
- **`charge-set` with neither `tax` nor `tip`** is `invalid_input`.
