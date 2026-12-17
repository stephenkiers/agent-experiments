# This ticket

## Environment and startup
- Python 3, standard library only. `python3 server.py` starts the server.
- Environment variables:
  - `PORT`: the port to listen on.
  - `DATA_DIR`: where all data is kept.
  - `ORGANISER_EMAIL`: the address of the first organiser, and the default `club_contact`.
  - `MAIL_SENDER`: a Python module name, default `outbox`.
  - `IMPORT_FILE`: a path, default unset.
  - `AUTH`: either unset or `header`.
- If `DATA_DIR/now.txt` exists, its ISO 8601 UTC time is the current time. Otherwise the real time is used.
- A restart with the same `DATA_DIR` picks up pending reminders and mail without losing or repeating any.
- The endpoints the tests call are in `CONTRACT.md`. The fields and behaviour below extend that contract.
- Operations: the club keeps a nightly copy of the whole `DATA_DIR` for 30 days. The server only has to leave its data safe to copy.

## Config (`DATA_DIR/config.json`)
- The file is a JSON object. All keys are optional, and a missing file is the same as `{}`.
- Keys and defaults:

| Key | Default |
|---|---|
| `club_name` | "Walking Club" |
| `timezone` | "Europe/London" |
| `reminder_days` | 2 |
| `reminder_hour` | 9 |
| `late_window_hours` | 24 |
| `guest_limit` | 1 |
| `empty_place_alert_hours` | 6 |
| `claim_hours` | 24 (accepted as a key, but it does not apply to late offers) |
| `club_contact` | `ORGANISER_EMAIL` |
| `login_link_days` | 7 |
| `session_days` | 90 |
| `login_requests_per_hour` | 3 |

- The file is read once at start.
- If the config is not valid JSON, has an unknown key, has a value of the wrong type, or names an unknown time zone, the server prints one plain line to stderr and exits with status 1. Example: `config.json: timezone 'Mars/Base' is not a known time zone.` There is never a silent fallback.
- All times are stored as UTC ISO 8601 strings ending in Z. They are converted to club time (config `timezone`, via `zoneinfo`) only in email text, written like "Sat 1 May 2027, 08:00" (24-hour HH:MM).

## Storage, ids, concurrency, durability
- Data is kept as JSON files in `DATA_DIR/store/`: `members.json`, `trips.json`, `bookings.json`, `mail.json`, `logins.json`, `sessions.json`, `counters.json`.
- All access goes through one small storage layer that a database could replace.
- Trips are records that can take extra fields later.
- Every write goes to a temporary file in the same folder, is flushed to disk, then is renamed over the old file. Files have mode 0600.
- One lock around each change makes sign-ups, accepts and drop-outs happen one at a time. Files are written before the reply is sent.
- A confirmed sign-up survives the server being killed.
- Exactly one member gets the last place, and the rest wait in arrival order.
- With 2,000 members and many trips open at once, a sign-up still replies within 1 second.
- Member, trip and mail ids are whole numbers starting at 1, counting up, and never reused.
- Login and session tokens are made with `secrets.token_urlsafe(32)`. Only their SHA-256 hashes are stored.
- A background thread checks the clock every 0.5 seconds for due reminders, empty-place alerts and clock jumps. It marks each as done in the store file before the mail is written, so each is sent exactly once, never repeated and never dropped across restarts.
- `DATA_DIR/server.log` has one JSON object per line with `at`, `level`, `member_id` (or null), `kind` and `text`. It covers every mail sent and every refusal. The server never rotates or deletes it.

## Responses and errors
- Every refused call has the body `{"message": "<a full plain sentence>"}`. No code names appear in messages.
- Status codes:
  - 400: bad input.
  - 401: missing or invalid session.
  - 403: wrong role.
  - 404: something that does not exist.
  - 409: a conflict.
  - 413: a body over 16 KB.
- A request body that is not valid JSON gets 400 "The request body is not valid JSON."
- A successful call with nothing else to return replies `{"ok": true}`. The exception is `POST /login/request`, which replies `{"message": "If that address belongs to a member, a login link is on its way."}`.
- Field validation:
  - Email must be a valid address of at most 254 characters.
  - Name is 1 to 100 characters.
  - Phone is optional, at most 30 characters, digits, spaces, plus and dashes only.
- Member emails are compared ignoring case and spaces.

## Login, sessions, auth
- `POST /login/request`:
  - A non-member address, or the address of a switched-off member, gets 200 with the standard message above and no email.
  - Something that is not an email address (for example "mary@") gets 400 "Please give a valid email address."
  - A member gets an email with subject "Your Walking Club login link" and a link like `https://club.example/login?token=abc123`.
- A login link works for `login_link_days` (7) and can be used more than once.
- Asking for a new link leaves earlier unexpired links working.
- A link that never existed, is older than 7 days, or belongs to a switched-off member gets 400 "This login link is not valid or has expired. Please request a new one."
- Rate limit: 3 links per email address per hour (`login_requests_per_hour`). Non-member addresses count too. Past the limit, no mail is sent and the reply is exactly the same 200 message as above. There is no per-IP limit.
- A session lasts `session_days` (90). After that a call gets 401 "Your session has expired. Please log in again."
- Sessions are sent as a Bearer token.
- A missing session, an unknown session, a logged-out session, or a session belonging to a switched-off member gets 401 "Your session is not valid. Please log in again."
- A member calling an organiser-only endpoint gets 403.
- `POST /logout` (any logged-in member) replies 200 and ends only that session. The member's sessions on other devices stay valid.
- With `AUTH=header`, the caller is the member whose address is in the `X-Member-Email` header, and `POST /login/request` is refused with a plain-sentence message. This is for the national association's single login.

## Members (organiser endpoints unless stated)
- `POST /members` takes `email`, `name`, `phone` and `organiser`.
  - It replies 201 with the id, and the member gets the welcome email with their first login link.
  - A duplicate email gets 409 "A member with that email already exists."
  - A member can be made an organiser with `"organiser": true`.
- Adding the address of a switched-off member switches the same member back on. The reply is 201 with the old id, name and phone are updated, and the welcome email is sent.
- `PATCH /members/{id}` takes any of `name`, `phone`, `email`, `organiser`. Only an organiser can change a member's email.
- `GET /members` replies `{"members": [{"id","name","email","phone","organiser","active"}]}` in id order, including switched-off members.
- `GET /members/{id}` replies with the same fields for one member. An unknown id gets 404 "There is no such member."
- `GET /me` (any logged-in member) replies with the member's own `id`, `name`, `email`, `phone` and `organiser`.
- `GET /members/{id}/data` replies with one member's name, email, phone and one entry per trip they went on, waited for or dropped out of. Each entry is `{"trip_id","title","starts_at","outcome": "going"|"waiting"|"dropped_out"}`.
- Removing a member switches them off and does not delete them. Nothing is erased.
  - Their sessions end.
  - Their places and waiting spots on future trips are freed and passed on by the usual rules.
  - They get no email.
  - Past trips still show them as they were.
  - An unknown member gets 404 "There is no such member."
  - A member who is already switched off gets 200 and nothing changes.
  - An organiser cannot remove themselves or the last remaining organiser. The reply is 409 "The last organiser cannot be removed."
- A request from a member to be erased is answered by an organiser: the club keeps trip history, so nothing is erased. Details of members who have left stay as they are, with no anonymising after any number of years.
- No payment, no refunds.

## Trips
- `POST /trips` (organiser) takes `title`, `starts_at`, `places`, `meeting_point` and an optional `contacts` list of member ids. The reply is 201 `{"id": 7}`.
- `PATCH /trips/{id}` (organiser) takes any of those same fields.
- Validation messages:
  - Title not 1 to 100 characters: 400 "The title must be 1 to 100 characters."
  - `meeting_point` missing or over 200 characters: 400 "Please say where to meet, in up to 200 characters."
  - `places` not a whole number from 1 to 500: 400 "A trip needs between 1 and 500 places."
  - `starts_at` not like 2027-05-01T08:00:00Z: 400 "The start time must be written like 2027-05-01T08:00:00Z."
  - Start in the past, on create or on change: 400 "A trip must start in the future."
  - A contact who is not an active organiser: 400 "Contacts must be active organisers."
  - An unknown trip number, for anyone: 404 "There is no such trip."
- `contacts` starts as the organiser who made the trip. `PATCH` can change it.
- Changing a trip that has started gets 409 "This trip has already started." A cancelled trip gets 409 "This trip has been cancelled."
- A change identical to the current values replies 200 and sends no email.
- Changing title, start time or meeting point emails everyone going or waiting with subject "<trip title> has changed". The email lists the new title, date, time and meeting point. A change to only places or contacts sends no such email.
- Changing the start time moves the reminder to the new time. It is sent again even if one was already sent for the old time.
- Moving the start so it is no longer inside the late window ends open offers. The free places go to the waiting people in order, each getting the "A place has opened up" email.
- Lowering `places` below the number already going is accepted and removes nobody. The trip is over-full and takes no more sign-ups: a member who signs up joins the waiting list at the next position. The organiser sorts it out. Waiting positions still count from 1.
- Raising `places` moves waiting people up by the normal rules, with mail. The first waiting booking that fits gets each free place, and a booking with a guest needs two places.
- `POST /trips/{id}/cancel` takes an optional `{"reason": "..."}`, and an empty body is allowed.
  - A reason over 500 characters gets 400 "The reason can be at most 500 characters."
  - Everyone going or waiting gets an email with subject "<trip title> is cancelled". With a reason, the email has the line "Reason: The leader is ill." With no reason, there is no such line.
  - The trip keeps `"cancelled": true` and `cancel_reason`.
  - No reminder is sent for a cancelled trip.
  - Cancelling an already cancelled trip replies 200 and emails nobody again.
- `GET /trips`:
  - Trips are ordered soonest first. Cancelled trips stay in with `"cancelled": true`.
  - Past trips are left out unless the call has `include_past=true` or a `from` earlier than now.
  - `from` and `to` filter by date range: a trip is listed when its start is at or after `from` and before `to`. Example: `?from=2027-05-01T00:00:00Z&to=2027-06-01T00:00:00Z`.
  - A bad `from` or `to` gets 400 "from and to must be times like 2027-05-01T00:00:00Z."
- Every trip, wherever returned, carries `places`, `places_taken`, `meeting_point`, `cancelled`, `cancel_reason` (null until cancelled) and `me`.
- `me` is `{"status": "going"|"waiting"|"offered"|"none"}`, with `position` when waiting. An offered member has no position.
- A member never sees how long the waiting list is.
- A member with a place also sees `going`: a list of `{"name": "Mary O."}` for the others going. A guest is its own entry, for example `{"name": "Tom R. (guest)"}`.
- A member waiting, offered, or with no place sees `going_count` instead of names.
- A shown name is the first word plus the first letter of the last word. "Mary O'Brien" shows as "Mary O." and a one-word name shows as it is.
- Phone numbers and full names are for organisers only.
- An organiser's view also carries:
  - `contacts` as a list of `{"member_id","name"}`.
  - `going`, with full names and `guest_name` per entry.
  - `waiting`, with full names, `guest_name` and `places_needed` per entry.

## Sign-up, drop-out, waiting list
- `POST /trips/{id}/signup` takes `{}` or any of `member_id` (organisers only) and `guest_name`. `POST /trips/{id}/dropout` takes `{}` or `member_id` (organisers only).
- Replies of signup, dropout and accept are `{"status": "going"|"waiting"|"none"}`, with `position` when waiting. A drop-out replies `{"status": "none"}`.
- Signing up with a free place replies `{"status": "going"}` and sends an email with subject "You're going on <trip title>". The wording is: "Hello Mary, you're going on Spring Ridge Walk on Sat 1 May 2027 at 08:00. Meet at: Car park by St Anne's church. To drop out, use the Drop out button on the trip page."
- Signing up for a full trip replies `{"status": "waiting", "position": 2}` (for example). The email has subject "You're on the waiting list for <trip title> (position 2)".
- Signing up while already going or waiting, or dropping out while not signed up, replies 200 with the same state as the first time (including the waiting position). Nothing changes and no email is sent.
- Dropping out while going or waiting replies 200 and sends an email with subject "You've dropped out of <trip title>".
- Sign-up or drop-out on a started trip gets 409 "This trip has already started." On a cancelled trip it gets 409 "This trip has been cancelled." After the start, a member who tried to drop out still shows as going.
- Sign-up and drop-out stay open until the trip starts. There is no deadline before the start.
- Promotion is first come, first served. There are no priority members and no limit on trips per member.
- A waiting member who stays on the list but moves up gets an email with subject "You've moved up to position 1 on <trip title>". It names the trip, gives its date and says how to drop out.
- Outside the last 24 hours (`late_window_hours`), a freed place goes straight to the first waiting booking that fits, with no confirmation step. That member gets an email with subject "A place has opened up on <trip title> - you're going".
- A booking fits if its places needed are at most the free places.
- If one place is free and the first person waiting needs two, a member signing up alone takes the place at once and the booking for two keeps waiting.
- When an organiser signs someone up or drops them out, the call carries `member_id`. The member's email gets the line "An organiser, Alex Kemp, did this for you." Without `member_id` an organiser acts for themselves.
- A non-organiser sending a `member_id` that is not their own gets 403 "Only organisers can act for another member."
- An organiser signing up a switched-off member gets 409 "That member has been switched off."

## Late window and accept
- Inside the last `late_window_hours` (24) before the start, a freed place is not given automatically.
  - Every waiting member whose booking fits is emailed an offer with subject "A place has opened up on <trip title> - first to accept gets it". It says the place goes to whoever accepts first.
  - Those members' `me.status` is "offered".
- `POST /trips/{id}/accept`: the first to call it gets the place and replies `{"status": "going"}`.
- The offer stays open until the trip starts. `claim_hours` does not apply.
- When one member accepts, other offers end at once. The other waiting members whose booking no longer fits get an email with subject "The place on <trip title> has been taken".
- When two places are free, two accepts can succeed one after the other. Only people whose booking no longer fits get the "taken" email.
- Accepting a place someone else just took gets 409 "That place has already been taken." and the member stays on the waiting list.
- Someone who is not waiting and tries to accept gets the same kind of plain message that the place has gone, for example "That place has already been taken."
- A member who is already going and accepts again gets 200 `{"status": "going"}` and nothing changes.
- Empty-place alert: if a place is still empty `empty_place_alert_hours` (6) before the start, the trip's contacts get one email with subject "Empty places on <trip title>: 3 still free" (the number is the places free). It is sent even if the trip never filled, and at most once per start time.

## Guests
- The sign-up body carries `guest_name` for a named guest. The booking counts 2 places in `places_taken`.
- A guest name that is empty or over 100 characters gets 400 "Your guest's name must be 1 to 100 characters."
- At most `guest_limit` guests (default 1) per member. More gets 400 "You can bring at most 1 guest." (the number comes from the limit).
- A booking with a guest needs more places than the trip has in total: 400 "This trip has only 1 place, so you cannot bring a guest." (the number comes from the trip).
- A waiting or promoted booking with a guest needs two places.
- `DELETE /trips/{id}/guest` takes the member's guest off and replies 200. The member keeps their own place. The freed place is passed on like any other free place. The member gets an email with subject "Your guest has been taken off <trip title>".
- If the member has no guest on that trip, the reply is 200 and nothing changes.

## Reminders
- One reminder per booking, sent `reminder_days` (2) before the start at `reminder_hour` (09:00) club time. It goes only to people with a place.
- The reminder wording is: "Hello Mary, <trip title> starts on Sat 1 May 2027 at 08:00. Meet at: Car park by St Anne's church. If you can't come, please drop out now so someone else can have your place."
- The subject starts "Reminder: <trip title>". This is not fixed by the client and lives in the template.
- A trip created, rescheduled, signed up for or promoted into after the reminder time, or a clock jump past the reminder time, sends the reminder at once, one time, to each member going who has not yet had one for that start time, as long as the trip has not started.
- Each reminder is sent exactly once, including across restarts.

## Mail
- One sender interface. `MAIL_SENDER` names a Python module with `send(message)`. The default is the built-in `outbox` module.
- `message` is a dict with the same keys as the outbox file.
- Outbox files are `DATA_DIR/outbox/<mail id>.json`, holding `id`, `to`, `subject`, `body`, `kind` and `reply_to`. Outbox files are never deleted automatically.
- Mail is plain text. Kinds are: login, welcome, signup, waiting, promoted, moved_up, offer, taken, dropout, changed, cancelled, reminder, guest_removed, empty_places.
- `reply_to` is a list of all the trip's contacts' addresses. It is never empty: when a trip has no contacts left, or the mail is not about a trip, it lists the `club_contact` address.
- Organisers get no emails about signups, dropouts or full trips. The only mail to contacts is the empty-place alert.
- Adding a member sends the welcome email, subject "Welcome to the Walking Club", with their first login link.
- Mail records in `mail.json` hold `id`, `member_id`, `to`, `subject`, `kind`, `created_at`, `delivered_at` (null if failed), `error` (null unless failed) and `failed_at` (null unless failed).
- When the sender raises an error, the triggering action still succeeds. The failed mail is kept and not retried, and the failure is written to `server.log`. Later mail to that member still goes.
- `GET /mail/failures` (organisers only) lists each failed mail as `{"id","to","subject","kind","error","failed_at"}`, newest first. A bounce or spam report is recorded the same way.
- Wording lives in `templates/<kind>.txt` beside `server.py`, one per kind. The first line is "Subject: ...", then one blank line, then the body. The secretary will reword them.
- Placeholders: `{member_name}`, `{trip_title}`, `{starts_at}`, `{meeting_point}`, `{position}`, `{reason_line}`, `{organiser_line}`, `{login_link}`, `{places_free}`, `{club_name}`. Each template may use only the ones that apply to its kind.
- All templates are read and checked at start. A missing file, a broken file or an unknown placeholder stops the server with one plain line naming the file. There is never a silent fallback.

## Export and import
- `GET /export` (organisers only) replies one JSON object `{"version": 1, "exported_at", "config", "members", "trips", "bookings", "mail", "failed_mail", "log"}`.
  - Each trip's bookings are in waiting order.
  - `log` is the organiser log.
  - Sessions and login links are left out, so everyone logs in again.
- When `IMPORT_FILE` names a file saved from `GET /export`, the server loads it into an empty `DATA_DIR` before it starts listening.
  - If `DATA_DIR` already holds club data, or the file is not a version 1 export, the server prints one plain line and exits with status 1.
  - Import keeps all ids, bookings in waiting order, reminders already sent and mail records.
  - Import writes no new outbox files and sends no mail.
- A short downtime is fine for moving machines.

## Tests
- A Python `unittest` suite in `tests/` starts `server.py` on a free port with a fresh `DATA_DIR`, moves the clock by rewriting `now.txt`, and reads the outbox files.
- It covers:
  - login and logout
  - who sees which trip fields
  - sign-up, waiting and drop-out
  - the late-window accept race
  - guests
  - reminders sent once after restart
  - trip changes and cancel reasons
  - member switch-off
  - mail failures
  - export followed by import into a fresh server

# Parked for later

- An organiser can see when each member last logged in (`last_login_at`).
- Each member can choose whether their name is shown to the others going (hide-name setting).
- Each member can say "do not offer me a place less than N days before a trip".
- A late offer is also sent as a text message to the member's phone.
- Tracking for each email whether it was delivered and whether it was opened. This includes `opened_at`, `POST /mail/{id}/opened`, the "https://club.example/m/<mail id>" footer line, `GET /members/{id}/mail`, and showing both per member to organisers.
- A guest can have their own email address (`guest_email`). The guest then gets the reminder, changed and cancelled emails, "You're a guest on <trip title>", and "Your place on <trip title> has ended".
- A trip can repeat on a schedule or be copied from an earlier trip.
- Trip emails carry a calendar file.
- Each member can set how many days ahead their reminder comes, or turn reminders off.
- `PATCH /me`, with members changing their own name, phone and settings.
- An organiser can add many members at once from a CSV file.
- A read-only committee role (`"role": "committee"`) that sees every trip and who is going but changes nothing.
- Membership expiry date (`expires_on`), with 403 "Your membership has expired. Please contact the club." on sign-up after it passes.
- The server log can be filtered by member and by date and is kept for two years.
- An organiser can mark who turned up (`POST /trips/{id}/attendance`, `turned_up`), and each member has a count of trips not turned up for (`trips_missed`).
- A trip has a difficulty grade, and the trip list can be filtered by grade.
- An organiser can download the list of who is going on one trip as a CSV file for printing.