# 0014 A likely duplicate is added and flagged

A purchase with the same merchant, date, currency and total as an earlier one that is not removed is
added, with a case naming the earliest such purchase and the reason. Merchants are compared trimmed,
upper-cased and then lower-cased. Totals are before returns. Adding takes one lock for matching, so
that two copies added at once cannot miss each other. A person closes a case by keeping the purchase
or removing it. Only an open case can be removed.

An undone purchase is not matched against. A case with either side undone is hidden, not rewritten,
so that bringing the purchase back restores it. A purchase matched while an earlier copy was undone
can be the original of another and still have its own case; when it is removed, the cases that
named it move to its original, and the old target is kept on record.
