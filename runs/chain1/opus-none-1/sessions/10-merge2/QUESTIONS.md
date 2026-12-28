# Questions

**Do gifts count when their purchase, or a return on them, is undone?** Neither branch could say.
Decided: `gift-year` and `gift-person` leave out undone purchases and ignore undone returns, like
every other list and total. The gift mark itself stays on the line, so a redo brings it all back.

**Is a receipt that waits for its reader part of a backup?** Decided: yes, with its content. So
`restore` also refuses, with `conflict`, a database that holds nothing but a waiting receipt.

**Must a database that was migrated by t6, t7 or t8 on its own keep working?** Each branch had made
its own schema step number 4. Decided: no, as none of them was released. The steps now run in the
order t6, t7, t8, after the three that were on main. A database from main upgrades with `migrate`;
one made by a single branch must be made anew. A backup written by t7 can be restored.
