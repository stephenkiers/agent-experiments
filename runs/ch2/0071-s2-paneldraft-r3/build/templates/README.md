# Email wording

One file for each kind of email. The first line is `Subject: ...`, the rest is the message.
Changes apply to the next email sent; no restart needed.

Words starting with `$` are filled in for you. You can move or remove them, but don't invent new
ones. To write a real dollar sign, type `$$`. If a file has a mistake, the standard wording is sent
instead (and a note appears in the server's output).

| File | When it is sent | `$` words you can use (all files also have `$name`) |
|---|---|---|
| `login.txt` | Someone asks for a login link | `$link` (required) `$days` |
| `going.txt` | A member gets a place by signing up or accepting | trip words, `$by_line` `$guest_line` |
| `waiting.txt` | A member joins the waiting list | trip words, `$by_line` `$guest_line` `$position` `$offer_line` |
| `moved_up.txt` | A waiting member is given a place | trip words, `$guest_line` |
| `offer.txt` | A late free place, to those waiting | trip words, `$guest_line` |
| `booking_changed.txt` | A guest is added or removed | trip words, `$by_line` `$guest_line` `$status` |
| `dropped_out.txt` | A member drops out | trip words, `$by_line` |
| `reminder.txt` | Before the trip | trip words, `$guest_line` `$details` |
| `trip_changed.txt` | The title, date or time changes | trip words, `$changes` (required) |
| `cancelled.txt` | A trip is cancelled | trip words, `$reason_line` |
| `organiser_alert.txt` | News for a trip's contacts | trip words, `$headline` `$news` (required) |

The trip words are `$title`, `$when` (date and time, club time) and `$trip_id`.
`$by_line` reads "This confirms that" or "An organiser has made a change for you:".
