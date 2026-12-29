# Questions

## C3 clashes with ADR 0023: should an exempt person's totals leave out tax?

**The clash.** C3 is about people who pay no sales tax, which means `totals` should put none of a
purchase's tax on them. ADR 0023 says tax and tip are added together and divided among each person,
project and nobody in proportion to what each has of the lines. A ticket does not overrule a record,
so this was not built.

**What was built.** `tax_exempt` on `person-add`, the new `person-set`, printing it from
`person-add`, `person-set` and `person-list`, and storing and backing it up (ADR 0025).

**What this means now.** An exempt person is still given a part of the tax in `totals`, the same as
anyone else. Marking someone exempt changes no amount.

**To decide.** May ADR 0023 change so that exempt people take no tax? If so, these also need
answers. The suggestion for each is not built.

1. Who takes the tax instead? Suggested: divide tax among those not exempt (people, projects,
   nobody), in proportion to their lines. Tip is still divided among everyone.
2. What if everyone with something on the lines is exempt, but the bill has tax? Suggested: it stays
   `unassigned`.
3. Does it apply to purchases already stored? Parts are worked out when read, so changing the flag
   would change past totals. Suggested: keep on each purchase who was exempt when it was added.
4. Should purchases with no exempt person keep today's rounding? Suggested: yes, so tax and tip
   are still divided together there.
5. Discounts come off each part including its tax (ADR 0024), so an exempt person's smaller part
   would also take less of a shared discount. Is that right? Suggested: yes.
