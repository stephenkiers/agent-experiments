# 0014 Returns come off when totals are read

A return is stored against its line and changes neither the line's amount nor its shares. What each
share gives back is worked out each time totals are read, from the shares the line has then, so a
line that is assigned or split again takes its returns with it. This is done only in
`src/core/returns.ts`: each return by itself, in the order added, divided in proportion to the share
amounts by the rule of record 0002. Because the result follows from what is stored, it is not stored
itself. A share never goes below zero: when rounding would ask more of it than it has left, the unit
comes off the next share that has one.

A return that is undone is left out, and is back in its old place in the order when it is brought back.
