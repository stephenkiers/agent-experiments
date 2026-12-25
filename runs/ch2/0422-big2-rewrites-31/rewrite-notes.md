# Notes on the rewrites

All 43 checks in the list are named by at least one rewrite that passes. None of them has `until`, so none
is left out.

## Two rewrites that fail: the check depends on one way of writing

- **T48a**, `transfer-mail-in-line.json`. The `transferred` mail says "You do not have a place yet: the trip is
  full, and you are number 1 in line for one." Ticket 48 asks that the mail say whether they are going or waiting;
  it fixes no word. The check wants a word that begins with `wait`. It could also accept wording such as `in line`,
  `queue` or `no place yet`, or compare the mail with that of a transfer that ends in `going`.
  (`transfer-mail.json` and `mails-as-fact-lists.json` reword the same mail with `wait` in it, and pass.)
- **T32a**, `export-people-key.json`. The export's list of members is under `people`, and files with `members` still
  load. The check reads `doc["members"]`. Ticket 32 speaks of "the list of members in the export", with `name` and
  `known_as` in it, but no ticket or contract states the key. This is the more arguable of the two: `members` is what
  the starting service already writes. The check could look for the entry in any top-level list.

## One check outside the list

- **T89c** fails with `trip-sheet-layout.json`, which writes `- Ann Lee + Tom + Sue: no room`. It wants a line that
  starts with `Ann Lee + Tom + Sue,`. Tickets 28 and 89 state the name, the ` + ` and the room, but neither the comma
  nor that nothing comes before the name. The rewrite does not name T89c in `only`, so `prove.py` does not show this.

## What little could be reworded

- T60b: `Former member` and `Guest` are fixed by ticket 60, and the check reads replies, not mails. The rewrite
  (`forgotten-log-words.json`) changes the log's words for what was done.
- T33c, T45b, T49b, T54c, T58b, T36a and T56a: the labelled lines (`Walk:`, `When:`, `Going:`, `Stars:`, `Kit:` ...)
  are fixed by their tickets and kept as they are. The words around them, the layout, and the order where none is
  stated are changed.

## How this was verified

`prove.py` could not be run as given: the sandbox does not let a process listen on a port
(`PermissionError: Operation not permitted` on bind). Instead, `prove.py`, the checks and the service were run with
their own code, the HTTP requests going to each server through a pipe instead of a port, and without the
`sandbox-exec` box. **A normal run of `prove.py service --only rewrites` is still to be done**; it should
list just `export-people-key` and `transfer-mail-in-line` under `bad`.

- The service as it is passes all 43 checks this way, and all 329 checks that are due after ticket 90.
- Each rewrite file was run through `prove.py`: all pass but the two above.
- Three builds, each with several rewrites at once, were put through the 329 checks, to see that no rewrite breaks
  another ticket. Between them they had every rewrite but `export-people-key`. Only T48a and T89c failed, as above.
- For all four export layouts, 443 saved clubs came back unchanged from a round trip, and files in the old layout
  (`old-export.json` included) were read as before.
