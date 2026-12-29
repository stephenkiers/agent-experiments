# Questions

## C3: people who pay no sales tax

1. **Does `person-set` change the totals of purchases already entered?** Decided: yes. The setting
   is how the person is now, and tax shares are worked out when totals are asked for (ADR 0023,
   0025). The other choice is to fix it per purchase, from the date the card was first shown.
2. **Who carries the tax when everyone with items on a bill is exempt?** P5 says "the others on the
   bill", and there are none. Decided: it counts as `unassigned`.
3. **Are items that are for nobody among "the others"?** Decided: yes. They take their part of the
   tax by their amount, as before (ADR 0023). Projects do too.
