
## Notes on lines and the monthly statement

**A line is a gift to Ana, and Ana also has a share on it. Is it an item on Ana's statement?** The
ticket says there is an item for each line on which the person has a share, and also "Gifts are not
items". Decided: it is an item, because of the share, and is also counted under `gifts`. So `total`
stays what `totals` counts for the person in those purchases. A gift on which the person has no share
is never an item. If a gift to oneself should be left out of the items, that is a one-line change in
`src/core/statement.ts`.

**Can a line of an undone purchase be noted?** Decided: no, `conflict`, as for every other change to
such a line (record 0019). Lines of a removed duplicate are `not_found`.

**Is taking away a note that is not there an error?** Decided: no. The line is printed with
`"note":null`.
