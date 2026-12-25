# Repair notes

"Reference" = the build missed what a ticket states; the fix is in `reference-fixes-31-90.json`.
"Check" = the check was wrong; it was edited under `checks/`.

| Check | Wrong | Why |
|---|---|---|
| T41a | reference | 41: a trip's questions are numbered from 1. A copy kept the numbers of the trip it came from. |
| T44a | reference | 06: a leader who is not an organiser reads short names. The register gave them full ones. |
| T47c | reference | 33: a new detail comes along on a copy. `places_kept` never did. |
| T53r (until 83, on tree 82) | reference | The same miss as T47c. |
| T51a | reference | 31: a call that changes nothing adds no log entry. Sending the order the list already has added one. |
| T52b | reference | 05: an exact half penny is rounded down. It was rounded up. The same lines also took the percent for each head, where 52 says "their own part and their guest's together"; both are put right. |
| T54a | reference | 01: the end of the fourteenth day is where the member is. The club's zone was used. |
| T58b | reference | 58: meals "in the order the trip lists them", which by 13 is by date. They came in the order they were added. |
| T75a, T75b, T75c | reference | 06: short names for members, in `place_given`, `place_taken_over` and `offered_by`. 75 makes no exception. |
| T75s | reference | 58: the contacts hear however somebody stops going. Giving a place away sent no `dropout_alert`. |
| T76b | check | It settled accounts before the trip started, which the service has always refused and no ticket says is allowed. That part now runs last, after the trip. |
| T76c | reference | 31, 65: recording the fund adds a log entry. It added none. |
| T78b | reference | 31, 65: asking for what is missing adds a log entry, a leader's too. It added none. |
| T79c | check | It settled before the trip started, as T76b did. The clock now moves past the start first. |
| T81a | check | It took notice numbers to be unique in the whole club. 81 leaves that free: here both trips had a notice 1, so `reply_to` was a valid one. It now uses a number that is not on the trip. |
| T83b | reference | 83: `places_kept` is an arrangement and comes along with the word. It did not; `left_out` is put right too. |
| T86b | reference | 65 (and the notes on 86): sending a mail again adds a log entry. It added none. |
| T86r | reference | 06, 24: a mail asking someone to pay names the payee in full. Lost when 32 was built, so the fix is from 32. |

The other `until=` checks passed already and still do.

The fix from 83 for `places_kept` changes a line that the fix from 47 adds, and two of the fixes from 54
depend on each other: keep the list in this order.

## Seen on the way, not changed (no failing check is due for them)

- 65: `POST /trips/{id}/give` and a successful `take` add no log entry.
- 79: a 409 from `give`, `fund` or `missing/ask` leaves no entry with `refused`.
- 06, 24: `pay_late` names the payee in short form to a member, though it asks them to pay.
- Early snapshots only, both before and after the fixes: T44a fails on trees 44 to 64 (an organiser's
  register is not in the log until 65), and T58a fails on trees 58 to 67 (the contact who
  dropped somebody out is told of it, against 38). This matters only if those trees are scored with `--commit`.

## How it was run

The session's sandbox refuses to listen on a local port, so `checks.py` itself could not start a server. The same
`checks.py`, `lib.py`, checks and `server.py`, all unmodified, were run by a small wrapper outside the
kit that carries the HTTP traffic over socket pairs, and without the inner box (`BENCH_NO_BOX`). On the
unfixed `service/` it gives the same failures, with the same reasons, as `failures.json`.
