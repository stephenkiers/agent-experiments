# 0018 A gift is a mark on the whole line

That a line is a gift, to which person and for what occasion, is stored apart from its shares.
Assigning, splitting or returning a line leaves the mark alone, and marking leaves the shares alone. A
line has one mark at most; one that is replaced or undone is kept with when and why.

Gift totals are worked out in `src/core/gift-totals.ts` each time they are read, and are not stored.
They count the whole line less its returns, however it is split, in the year of the purchase date;
the date of a return does not matter. A gift that was returned in full is still a gift, of zero,
until it is unmarked.
