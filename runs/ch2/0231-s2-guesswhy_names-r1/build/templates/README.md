# Email wording

One file per kind of email, named `<kind>.txt`. The first line is `Subject: ...`, then a blank
line, then the message. Edits apply to the next email; no restart is needed.

Put fields in curly brackets, exactly as spelled here. Use only the fields listed for that file.
If a file is missing, has no `Subject:` line or uses an unknown field, the built-in wording is
used instead and a note goes to `server.log`.

Every trip email: `{name}` (the person it is for), `{title}`, `{starts_at}` (club time, e.g.
`Sat 02 May 2027 at 08:00`), `{contacts}` (the organisers to ask).

Extra fields:

- `login.txt`: `{name}`, `{link}`, `{valid_days}` (no trip fields)
- `waiting.txt`: `{position}`
- `cancelled.txt`: `{reason}` (a line like `Reason: ...`, or empty)
- `trip_changed.txt`: `{old_title}`, `{old_starts_at}`
- `organiser_action.txt`: `{organiser}`, `{action}` (e.g. `signed you up for`)
- `guest_changed.txt`: `{status}` (going or waiting), `{guests}`
