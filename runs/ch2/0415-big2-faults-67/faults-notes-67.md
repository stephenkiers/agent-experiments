# Notes on the faults for tickets 67 to 72

30 checks, 30 fault files. No check was found too weak to be tripped.

## Written against an earlier tree

- `T68r` has `until=87`, so its fault has `"at": 86` and its `old` text is from `kit/big2/trees/86`. It needs
  `--trees kit/big2/trees`. All the others are against `service/`.

## How they were verified

`prove.py` could not give a real result where these were written: the sandbox refuses to bind a local port
(`PermissionError: [Errno 1] Operation not permitted`), so no server could start.

**It still reported all 30 faults as good.** `checks.run_one` turns any exception into `ok: False` ("check
broke: ..."), and `prove.py` takes every failed check as tripped. The same run on the clean service fails every
check too. Where servers cannot start, an empty `bad` proves nothing. It would be safer if `prove.py` refused a
`why` that begins with `check broke:` or `the server did not start`, or first ran the checks on the clean tree.

They were verified with a temporary script outside the kit instead. It replaces only `Club.start` and
`Club.call`: the real service runs as its own process, with its own request handler, clock thread, data folder
and outbox, but requests go through stdin and stdout. It also runs without the `sandbox-exec` box of `club.py`.
The checks themselves were unchanged. Results:

- clean `service/`: the 29 checks due there pass; clean `trees/86`: all five of ticket 68 pass;
- each fault: the check it names fails, on a `need(...)` about the thing the fault breaks;
- each r and s fault: the other checks of the same ticket still pass, so the ticket's own feature works.

`prove.py` itself should still be run once where local ports are allowed.

## Remarks

- `T71b`: its fault (the cook's full name for every reader) also trips `T71c`, which reads the cook's name too.
- `T71r`: its fault breaks the `meal_moved` half only. The half about `room` mail is not shown to fail by it.
- `T68s`: its fault breaks `leader_gone` only. The half about `meal_cook_gone` is not shown to fail by it.
- `T72r`: its fault breaks `answers_by` only. The half about `pay_by` is not shown to fail by it.
- `T72s`: its fault breaks the day of the sheet only. The half about the year in `/me/history` is not shown to
  fail by it.
