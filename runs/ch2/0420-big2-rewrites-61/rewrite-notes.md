# Notes on the rewrites

16 rewrites name 56 of the 57 checks. 13 rewrites pass, and between them they cover all 56.
Three rewrites fail one check each. In each case the check is at fault, so the rewrite stays.

## Checks at fault

| Check | Rewrite that fails | What the check asks that no ticket states | Possible repair |
|---|---|---|---|
| T64s | `export-room-price-name` | A field called exactly `price_pence` in the export. Ticket 05 only wants whole pence in a field whose name ends in `_pence`; ticket 22 only wants the export to carry each room's price, and states `price_pence` for `GET /trips/{id}/cabins` (unchanged here). | Drop the `k == "price_pence"` line. The `h61_whole_pence(doc, 4193, ...)` below it already tests ticket 05's rule. |
| T89c | `sheet-room-after-dash` | A comma straight after the guests on the trip sheet (`startswith("Ann Lee + Tom + Sue,")`). Ticket 28 states the name, `+ <guest name>` and the room or `no room`, but not what separates them. The rewrite gives `Ann Lee + Tom + Sue - no room`. | Leave the comma out of the text looked for. |
| T90c | `thanks-stars-first` | `People:` before `Stars:` in the `leader_thanks` mail. Ticket 90 names both lines and gives no order (tickets 45 and 71 say "in this order" where it matters). | Compare the lines sorted. |

Each of these checks also passes with another rewrite that keeps the detail above.
T22c, which is not in the list, fails with `export-room-price-name` too, for the same reason as T64s.

## Left out

T63c has `until=87`: ticket 87 reverses its rule, so it is not due on the finished service and fails on
it unchanged. No rewrite names it. On `trees/86`, where it is due, it passed with a reworded
`guest_off` mail (tried outside the kit).

## How this was verified

`prove.py` could not start its servers here: the sandbox refuses to bind a local port. The kit's own
`prove.py` and checks were run through a scratch harness instead. It starts the real `server.py` as a
separate process and passes each request to its request handler over a pipe. Only the socket and the
kit's `sandbox-exec` box were missing; no file of the kit or of `service/` was changed.
**The plain command still has to be run once where ports are allowed:**

    BIG1_KIT=$PWD/kit/big2 python3 kit/big2/prove.py service --only rewrites

It should list exactly the three rewrites above under `bad`, and so exit with 1.

To see that the rewrites are equivalent beyond the checks they name:

- The nine passing wording rewrites applied together, and the four passing export rewrites applied
  together, each pass all 329 checks without an `until`.
- 108 exports written by the unchanged service load into the rewritten one as the same records, also
  after a further export and import. Exports from before the changes are loaded by the checks.
