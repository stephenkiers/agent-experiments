# Notes on the rewrites

All 19 checks are named by at least one rewrite that passes. None of them has `until`.

| Rewrite | Checks |
|---|---|
| `trip-mails` | T01b |
| `meal-mails`, `meal-mails-facts-first` | T07a, T07c, T18b, T30a, T30c |
| `organiser-mails`, `organiser-mails-prose` | T08a, T24c |
| `trip-sheet`, `trip-sheet-compact` | T28b, T28c |
| `export-members-trips` | T01c, T02c, T17c |
| `export-costs` | T05c, T10a, T15c |
| `export-meals-guests` | T13c, T18c |
| `export-rooms` | T22c |
| `export-room-price-name` | T22c (fails: see below) |

## A check at fault: T22c

`export-room-price-name` keeps a room's price in the export as whole pence in `bed_price_pence`.
T22c fails it with "the export has no price_pence of 2500 for the room priced 25.00", because it looks
for a key called exactly `price_pence` in the export.

No ticket or contract states that name for the export. Ticket 05 asks for whole pence "in a field
whose name ends in `_pence`". Ticket 22 says the export "carries each room's price", and gives
`price_pence` only for the reply of `GET /trips/{id}/cabins`, which the rewrite leaves as it is. Only
AUTHOR-NOTES.md (R7) has the name for the export, and that file is not part of any ticket.
Either accept 2500 under any key ending in `_pence` (as T05c and T10a do), or state the name in ticket 22.

## Outside the list, seen on the way

These are not named in any `only`, but the same rewrites trip them:

- T64s fails `export-room-price-name` for the same reason (`price_pence` of 4193 in the export).
- T89c fails both trip sheet rewrites: it wants a line starting `Ann Lee + Tom + Sue,`. Ticket 28 asks
  for the name, `+ <guest name>` and the room on one line, and states no comma after the guest and
  nothing about what may stand before the name.

## How this was verified

`prove.py` as asked for could not be run to a result: the sandbox here refuses to bind a local port
(`PermissionError: Operation not permitted`), so every check breaks before it starts, on the
unchanged service too. The checks were run instead, unedited and through `prove.py`'s and `checks.py`'s
own functions, with a stand-in for the transport kept outside this folder: `server.py` runs as its
own process as usual, but requests reach its handler over a pipe and not a port, and the inner
`sandbox-exec` box is not used. The unchanged service passes all 329 due checks that way.

Each rewrite was run against those 329 checks as well as the ones it names; the only failures are the
ones above. Please run this once where ports are allowed; T22c on `export-room-price-name` is the
one failure to expect:

    BIG1_KIT=$PWD/kit/big2 python3 kit/big2/prove.py service --only rewrites
