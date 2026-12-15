# Email wording

Each kind of email is one file here, `<kind>.txt`. The first line is the subject; the rest is the body.
Changes take effect for the next email sent; no restart is needed.

Write `{name}` where a value should go. Unknown names are left blank.

Names: `{member_name}`, `{trip_title}`, `{trip_start}` (club time, 24-hour), `{guest_name}`, `{position}`,
`{reason}`, `{changes}`, `{link}`. Also available: `{guest_line}` ("Your guest: Jo." or nothing) and
`{reason_line}` ("Reason: ..." or nothing).

Kinds: login, signup, waiting, dropout, promotion, late_place, trip_changed, trip_cancelled,
contact_notice, organiser_action, reminder.
