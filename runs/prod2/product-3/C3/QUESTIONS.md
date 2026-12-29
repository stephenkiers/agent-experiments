# Open questions, and what was decided

## C3: people who pay no sales tax

**Does changing `tax_exempt` move the tax on purchases already stored?**
Decided: yes. Tax is divided when totals are asked for (ADR 0023), from who is exempt at that time.
So giving someone a card today also takes their part of the tax off older purchases, and puts it on
the others. If it should only count from some date, or for purchases added afterwards, each purchase
or exemption needs to record that.

**Who carries the tax when only exempt people have anything that costs something on a bill?**
Decided: nobody; it shows as `unassigned`. An exempt person carries none (product P5), and `totals`
must still add up.

**Do items for nobody still take their part of the tax?**
Decided: yes, as before. That part stays unassigned until the items are given to someone.

**Do the `people` entries of `totals` show `tax_exempt`?**
Decided: no. `person-add`, `person-list` and `person-set` print it. One existing test built its
expected `totals` entry from the whole person, and now names `id` and `name` itself.
