# Open questions, and what was decided meanwhile

## Tax and tip

1. **How are tax and tip shared out?** The ticket says each total includes "their part" without
   saying what the part is. Decided: in proportion to what each has of the purchase's lines, the two
   together, with unassigned items taking their proportion too (ADR 0023). Real tax can differ by
   item (untaxed groceries, say); nothing records that.
2. **Does a return give back tax or tip?** Decided: no. A return takes off the line amount only, so
   a fully returned purchase still counts its tax and tip, for whoever had the items. If the shop
   refunded the tax, set the new amount with `charge-set`.
3. **All lines are zero but there is tax or a tip.** Decided: it is unassigned.
4. **Do search bounds, counts and duplicate detection use the new total?** Decided: yes, `total`
   means items plus tax and tip everywhere. So two otherwise equal purchases with different tips are
   not flagged. `charge-set` does not look for duplicates again (ADR 0016: flagged when added).
5. **Does a gift's amount include tax?** Decided: no, it stays the line amount less returns.
6. **`charge-set` with neither `tax` nor `tip`, or on an undone purchase.** Decided:
   `invalid_input`, and `conflict` as for other changes to an undone purchase (ADR 0020).
7. **Receipts.** The two receipt layouts have no place for tax or tip, so a purchase read from a
   receipt has neither until `charge-set`. Should the layouts learn them?
