# Notes on the faults for tickets 55 to 60

- Checks proved on an older tree, because a later ticket reverses their rule: **T56s** (`"at": 73`) and
  **T58r** (`"at": 86`). kit/big2/trees/ is there; run the prover with `--trees kit/big2/trees`.
- **T55c is weak in one place.** In the last hours it looks only at the status of the member who has a clash
  (`waiting`, 1), not at their mail. With the clash test taken out of `_ask_everyone_waiting` in
  club/places.py, that member is sent the mail offering the place, against the ticket ("not offered it"),
  and T55c still passes: `may_accept` hides the offer from the status. Looking for a mail of kind `offer` to
  them there would catch it. The fault in T55c.json is another one (moving up in spite of a clash), which
  the check does catch.
- **T58r** needs two edits: the sender is left out of a message in two places (`send_message` in office.py and
  `NOT_TO_CAUSER` in notices.py).
- How these were verified: the sandbox does not allow binding a local port, so prove.py could not start servers.
  Run there it reports every fault as ok, but only because each check broke with a PermissionError; `prove`
  counts a broken check as a tripped one. The checks and `prove()` were run instead with the service's
  requests going through a pipe in place of the socket (a throwaway driver, not in this folder; the server
  was not boxed by sandbox-exec). Please run the real prover once where ports can be bound.
