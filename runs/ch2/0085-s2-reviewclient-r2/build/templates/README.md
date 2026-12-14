# Email wording

One file per kind of email. Edit them in any plain-text editor; changes apply to the next email, with no restart.

- The first line must start `Subject:`. Everything after it is the message.
- Words beginning with `$` are filled in automatically. Leave them spelled as they are.
- Don't rename the files.
- If a file is missing or has no `Subject:` line, the server will not start. If it gets that way while the
  server is running, the previous wording is used and the problem is logged.

| Word | Meaning | Used in |
|---|---|---|
| `$name` | the person being written to | all |
| `$link` | the login link (login.txt), or the login page | all |
| `$title`, `$when` | the trip and its date and time | all but login |
| `$days` | how long a login link lasts | login |
| `$guest` | a line about their guest, or nothing | signed_up, waiting, promoted, guest_added, reminder |
| `$by_organiser` | says an organiser did it, or nothing | signed_up, waiting, dropped_out, guest_added, guest_removed |
| `$news` | what has happened | place_free, changed, organiser_alert |
| `$reason` | why it was cancelled, or nothing | cancelled |

| File | Sent when |
|---|---|
| login | someone asks for a login link |
| signed_up | someone gets a place by signing up or accepting |
| waiting | someone joins the waiting list |
| promoted | someone is moved up automatically |
| place_free | a place frees up shortly before a trip (to everyone waiting) |
| dropped_out, guest_added, guest_removed | a booking changes |
| reminder | before the trip |
| changed, cancelled | a trip is changed or cancelled |
| organiser_alert | to the trip's contacts about short-notice changes |
