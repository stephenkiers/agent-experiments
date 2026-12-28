# 0013 Each return is placed on shares, and the placing is stored

Returns are placed one at a time, in the order added. Each share takes a part in proportion to its
amount, rounded down to the currency's smallest unit; what is left over goes one unit each to the
shares in order. No share gives more
than it has left: the excess passes to the shares in order, and what none can give comes off
unassigned. Each part is stored with its reason. When the shares of a line are replaced, the parts
are retired and every return is placed again on the new shares.
Undoing or bringing back a return does the same, over the returns that are not undone, in the order
added. So the result is as if an undone return had never been made. A return is brought back only
when the line still has room for it.
