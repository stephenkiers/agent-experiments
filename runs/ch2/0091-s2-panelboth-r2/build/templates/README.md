# Rewording the emails

Each kind of email has its own file here. Edit it in any plain text editor and save.
The next email uses the new wording; nothing needs restarting.

A file must have a `Subject:` line, then a blank line, then the message:

    Subject: You have a place on {title}

    Hello {name},
    ...

Words in `{curly brackets}` are filled in when the email is sent. Use only the ones
listed for that file. If a file is missing or has a mistake (an unknown or unclosed
bracket, no subject), the original wording is sent instead, so the email still goes,
and a warning is written to `server.log` in the data folder. After editing, check
that the next email looks the way you expect.

| File | Sent when | Can use |
|---|---|---|
| `login.txt` | someone asks for a login link | `{name}` `{link}` (must be kept) `{link_days}` `{login_page}` |
| `welcome.txt` | a member is added | `{name}` `{login_page}` |
| `going.txt` | a member has a place | trip words |
| `waiting.txt` | a member joins the waiting list | trip words, `{position}` |
| `dropped.txt` | a member drops out | trip words |
| `free_place.txt` | a place comes free in the last hours | trip words, `{free_places}` |
| `time_changed.txt` | a trip's time changes | trip words, `{old_starts_at}` |
| `cancelled.txt` | a trip is cancelled | trip words, `{reason_line}` |
| `reminder.txt` | before a trip | trip words |
| `late_dropout.txt` | to a trip's contacts, on a late drop-out | `{name}` `{title}` `{starts_at}` `{dropped_name}` `{waiting_count}` `{login_page}` |

"Trip words" are `{name}` `{title}` `{starts_at}` `{guest_line}` `{organiser_note}`
`{login_page}`. `{guest_line}` and `{organiser_note}` are empty when they don't apply.

If there is also a `templates` folder inside the data folder (made when the club's data
was moved from another server, if the wording there differed), a file in it is used
instead of the one here. Edit that one, or delete it to use this one.
