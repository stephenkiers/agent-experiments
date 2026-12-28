# 0015 Returns are taken off when reading

A return is stored as its own record on a line. A purchase's total and a line's amount and shares
are never rewritten. What is left of each share is worked out when totals are asked for, from the
shares the line has then, so a return follows the line when it is assigned or split again. Each
return is divided with `divide` (ADR 0002), no share giving more than it has left. It is fixed
arithmetic on stored records, so its result is not stored.
