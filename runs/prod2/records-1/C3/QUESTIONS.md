# Open questions

## C3: tax exemption

**Does a change with `person-set` apply to purchases already stored?**
Decided: yes. Totals use the exemption a person has when they are asked for, as they use the shares
the lines have then (ADR 0023). So `person-set` changes what totals say about earlier purchases,
also ones whose bill charged tax before the person had a card. If an exemption should count only
from when it was given, purchases need to know who was exempt at the time. Ended exemptions are
kept, but when one began is not stored.

**Who carries the tax when everyone with a part of the purchase is exempt?**
Decided: it is `unassigned`, so that the tax stays as the bill says and `totals` still add up.

**Do exempt people still pay their part of the tip?**
Decided: yes. The ticket speaks only of sales tax.

**ADR 0023 said tax and tip are divided among everyone in proportion to the lines.**
Decided: the ticket adds a case that record did not cover, rather than asking for something it
rules out, so the record was rewritten. If it was meant to hold for exempt people too, the change
to `totals` should be taken out.
