# Notes on the faults for tickets 49 to 54

24 checks, 24 fault files. No check was found too weak: each fails with its fault in, for the reason meant.

## Checks proved on an earlier tree (`at`)

| Check | until | at |
|---|---|---|
| T51s | 65 | 64 |
| T53r | 83 | 82 |
| T53s | 70 | 69 |

## How they were verified

`prove.py` could not verify anything where these were written: the sandbox refuses to bind a port, so every
check "fails" with `check broke: PermissionError` and prove.py counts that as a tripped fault. Its clean
summary from such a run means nothing. **Run prove.py once where servers can start.**

Instead, the unchanged checks were run against the real service code (request handler, clock watcher, mail
outbox) with requests passed over a pipe in place of a port. That harness is not part of the kit. Each check
passed on the clean tree (service/, or its `at` tree) and failed with its fault in. With each retention fault
(T51r, T51s, T52r, T52s, T53r, T53s) in, the a, b and c checks of the same ticket still passed.

## A weakness in prove.py (not changed)

For faults it treats any failure as a trip, including `check broke: ...` and a server that did not start. It
would be safer to refuse those reasons, and to run each check on the tree without the fault first.
