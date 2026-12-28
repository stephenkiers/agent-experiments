# 0017 Search matches in the core

The rules for which purchases a search finds are written once, in `src/core`. The core asks storage
for the purchase list, narrowed by currency, and applies the other filters and then `offset` and
`limit` itself. Postgres and the in-memory stand-in therefore cannot disagree, and how letters
match does not depend on the database's locale. Every search reads the whole list in that currency;
moving filters into storage is worth it only once that is measurably slow.
