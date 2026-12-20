# Fault notes, tickets 01 to 10

I could not run the faults here: the sandbox does not let a server bind a local port (every check
broke with `PermissionError: [Errno 1] Operation not permitted`). I traced each fault through its
check by hand. I also applied every edit to a copy of the service: each `old` occurs exactly once,
and every edited file still compiles.

Every check from T01a to T10c has a fault that should trip it. Two checks have a part that no
narrow fault in this service can reach:

- **T08c** (`no_bed_not_for_cancelled_started_or_roomless`): the "no mail" half does not catch the
  obvious mistakes. Drop the `not hut.rooms` guard in `_no_bed_alerts` and nothing changes, because a
  trip that never had rooms has `hut is None`, so `settle_all` skips it. Run the alert for started
  trips as well and still nothing changes, because `settle` no longer runs after the start, so
  `assigned` still holds everyone. A cancelled trip has nobody going. So the fault targets the other
  half of the check: the `no_bed_alert: "yes"` start-up refusal.
- **T03c** (`Back in the room last told ... someone only waiting gets no room mail`): in this service,
  room mails only ever go to people going (`_tell_people` loops over `trip.going`). So a fault that
  breaks R5 at this point (the `_kept_from_waiting` filter) cannot show up in this check. The fault
  breaks the other half instead: no mail when someone is back in the room they were last told.
