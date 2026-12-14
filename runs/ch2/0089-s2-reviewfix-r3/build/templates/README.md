# Email wording

Each file here is one kind of email. The first line must start with `Subject:`; the rest is
the message. Save the file and the next email uses the new wording, with no restart.

Words starting with `$` are filled in for you. To write a real dollar sign, write `$$`.
A word that is mistyped, or does not belong to that email, stops the email being sent: it
waits, and is listed at `GET /mail/failures` until the file is put right.

| Word | Meaning | Where it works |
|---|---|---|
| `$name` | the member's name | all except `late_place_organiser` |
| `$trip`, `$when` | trip title, and date and time | all except `login` |
| `$site` | the club website address | all |
| `$club_contact` | the club's shared address | all |
| `$link`, `$days` | login link (must be kept) and how long it lasts | `login` |
| `$free` | number of free places | `place_free`, `place_free_with_guest`, `late_place_organiser` |
| `$what`, `$waiting` | what happened, and who is waiting | `late_place_organiser` |
| `$summary` | what the booking now is | `booked_by_organiser` |
| `$old_title` | the title before the change | `changed` |
| `$reason` | why, if a reason was given (otherwise nothing) | `cancelled` |
