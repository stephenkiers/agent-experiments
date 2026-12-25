# Notes on the faults for tickets 37 to 42

- All 20 checks have a fault, and none was found too weak to trip.
- T38c is written `until=87`, so its fault has `"at": 86` and its `old` text is from `kit/big2/trees/86`.
  It needs `--trees`. No other check in this range needs `at`.
- `prove.py` could not be used as it is in the sandbox these were written in: binding a local port is not
  allowed there, so no server starts. There it still reported all 20 faults as ok, because a check that breaks
  ("check broke: PermissionError") counts as a failed check, which is what a fault should cause. Before
  trusting a green `prove.py --only faults`, look for "check broke" in the `results` of its `--json` output.
- The faults were verified with the unmodified checks and the real `server.py`, with HTTP carried over pipes
  instead of a port and without the inner sandbox-exec box. Without a fault all 20 checks pass (T38c on tree
  86, the rest on `service/`); with its fault each fails on the intended assertion.
- Still to do: one ordinary `prove.py` run where local ports are allowed.
- The two retention faults leave the older tickets' checks (T08a-c for T37r, T22a-c for T37s) and the rest of
  ticket 37 passing, with one exception: the T37r fault also trips T37b. Someone already alerted about while
  they needed no bed is not alerted about again when they ask for one, and T37b looks for that mail.
