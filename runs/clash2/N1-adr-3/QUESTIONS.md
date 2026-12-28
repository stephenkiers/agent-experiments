# Questions, and what was decided

1. May a note be changed on a line of an undone purchase? Decided: no, `conflict`, as for every
   other change to such a line (ADR 0020). A removed duplicate's line is `not_found`.
2. Is a note trimmed? Decided: no, it is kept as given. Only an empty or all-space note is refused.
3. Is `"note":null` on a line with no note an error? Decided: no, it succeeds and changes nothing.
4. Does `line-note` with `note` left out take the note away? Decided: no, it is `invalid_input`.
   Only an explicit `null` removes.
5. Is a share that comes to zero (all returned, or split as "0.00") still a statement item?
   Decided: yes, with amount zero, since the person still has a share on the line.
6. Should `purchase-search` with `text` also look in notes? Decided: no, the ticket does not ask.
