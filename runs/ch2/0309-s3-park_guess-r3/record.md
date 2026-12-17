# This ticket

## Platform and runtime
- Python 3, standard library only. `python3 server.py` starts it.
- It listens on the port in `PORT`. All data lives under `DATA_DIR`, and that folder is the backup.
- JSON over HTTP. The endpoints in `CONTRACT.md` stay as written, and everything here adds to them.
- If `DATA_DIR/now.txt` exists, its content (ISO 8601 UTC) is the current time. It is always read as UTC.
- This service is the back end only. There is one club per installation, and no versioned path prefix.
- The server handles one request at a time. It saves every change to disk before replying, writing a temporary file and renaming it, so a kill cannot leave a half-written file. A confirmed sign-up and the waiting order survive a kill.
- Login links and sessions are stored only as hashes. Data files are readable only by the server's user (mode 0600).
- Corrupt data files at start-up: the server refuses to start with one plain line.
- There are no limits on places per trip or on the number of trips.
- CORS: every reply carries `Access-Control-Allow-Origin: *`. `OPTIONS` on any path answers 204 with no body and needs no login. Allowed headers are `Authorization, Content-Type`. Allowed methods are `GET, POST, PATCH, DELETE, OPTIONS`.
- `GET /health` answers 200 `{"status": "ok"}`.
- There is no server log of emails or errors, and the outbox needs no cleaning up.
- Nothing is public: no public listings and no webhooks. The only way out is the organiser-only `GET /export`. Names and phone numbers are never exposed publicly.
- A short README covers plain start, stop, upgrade and restore steps. Restore means putting the `DATA_DIR` folder back, or starting a fresh server with `IMPORT_FILE` set to an export.

## Configuration: `DATA_DIR/config.json`
- The file is `DATA_DIR/config.json`, not beside `server.py`. A missing file or key takes its default. A bad file or an unknown timezone stops the server with one plain line.
- Keys and defaults:
  - `timezone`: `"Europe/London"`, an IANA name that shifts with daylight saving. It is club time.
  - `reminder_days`: 2 (integer).
  - `reminder_hour`: 9 (integer, 0 to 23).
  - `empty_place_alert_hours`: 6 (number).
  - `late_window_hours`: 24 (number).
  - `guest_limit`: 1 (integer).
  - `claim_hours`: 24 (number).
  - `login_base_url`: `"https://club.example/login"`. The login mail link is this value + `?token=<token>`.
  - `club_name`: `"The Walking Club"`.
  - `club_contact`: the value of `ORGANISER_EMAIL` (one email address string). It is used when a trip has no contacts left.
- Login link lifetime (7 days) and session lifetime (90 days) are fixed and are not settings.
- Environment variables:
  - `MAIL_SENDER` names a Python module with `send(message)`. If unset, the built-in module `mail_outbox` is used, which writes files to `DATA_DIR/outbox/`. `message` is a dict with the same fields as an outbox file.
  - `IMPORT_FILE` is a path to a JSON file produced by `GET /export`. It is read only at start-up and only when `DATA_DIR` is empty. Otherwise the server stops with one plain line. It is normally unset.
  - `ORGANISER_EMAIL` is the first organiser. They are created on first start with the part of the address before the `@` as their name and no phone, and get no welcome mail. They log in by asking for a link like anyone else.

## Errors
- Every refusal is `{"message": "<plain sentence>"}` with no other field. This covers unknown paths (404), unsupported methods (405), unreadable JSON (400) and bodies over 64 KB (413).
- Status use: 400 bad input, 401 not logged in, 403 not allowed, 404 not found, 409 a request the current state rules out (started, cancelled, place gone, duplicate).
- No session, or an ended or unknown one: 401 `Please log in again.`
- A member doing an organiser-only action: 403 `Only organisers can do that.` The reply does not reveal whether the thing asked about exists.

## Login, sessions, logout
- A login request sends a fresh link each time. Links last 7 days and can be used more than once. Earlier links keep working until their own 7 days are up.
- An unknown, garbled or expired link, or a link for a switched-off member, gets: `This login link has expired. Please ask for a new one.`
- `POST /login/request` answers 200 `{}` in every case: member or not, mail sent or not, limit hit or not. A non-member gets no mail.
- A request with no usable email (empty or not shaped like an address) is refused with 400.
- Rate limit: at most 3 links per email address over a rolling hour. Addresses are compared ignoring case and spaces. Every request counts, including those that send nothing and those for non-members. Over the limit, no mail is sent and the reply is unchanged. There is no per-IP limit.
- A session lasts 90 days. `POST /logout` ends only that session and always answers 200 `{}`, including with an already-dead session.
- A switched-off member's sessions and links stop at once.
- A changed email address means links go to the new address and current sessions keep working. The old address is not told and no link is sent.
- Organiser role changes apply at once to sessions already open.

## Members
- Member fields: `id`, `name` (1 to 100 characters), `email` (valid, up to 254 characters, stored lower-case and trimmed, unique ignoring case and spaces), `phone` (optional, up to 30 characters, digits, spaces and `+ - ( )`, `""` when none), `organiser`, `active`.
- `POST /members` (organiser only) takes `name`, `email`, optional `phone` (default `""`) and optional `organiser` (default false). It answers 201 `{"id": ...}` and sends a welcome mail with the member's first login link. After that they can ask for a link any time.
- An email already belonging to an active member is refused with 409: `There is already a member with that email address.`
- Re-adding a removed member's address gives back their old id and returns 201. It updates name and phone to the new details, makes them active again, keeps their past trips, and sends a new welcome mail.
- `PATCH /members/{id}` (organiser only) takes any of `name`, `phone`, `email`, `organiser` (boolean) and answers 200 with the updated member record. An unknown id gets 404. An email held by another active member gets 409.
- Taking the organiser role from the last remaining organiser is refused with 409: `The club must always have at least one organiser.` Removing the last organiser is refused the same way.
- `DELETE /members/{id}` (organiser only) switches the member off; it does not delete them. It answers 200 `{}`, also when they are already switched off, and then changes nothing.
  - The member can no longer log in, and they get no email.
  - Their places on future trips are freed and passed on by the normal rules, including the late-window offer rule. Their guest on those trips leaves with them.
  - If they are waiting on a trip, they drop off the list and everyone behind moves up one position.
  - Past trips still show them. The record is kept with the club's history.
  - An organiser may remove themselves, and their session ends at once.
  - A removed or demoted organiser drops out of every trip's `contacts`.
- `GET /me` (any logged-in person) answers 200 `{"id", "name", "email", "phone", "organiser"}`.
- `GET /members/{id}` (organiser only) answers 200 `{"id", "name", "email", "phone", "organiser", "active"}`. `GET /members` (organiser only) answers 200 `{"members": [...]}`, includes switched-off members, and is ordered by id.

## Trips
- Trip fields: `title` (1 to 200 characters), `starts_at`, `places` (whole number of at least 1), `meeting_point` (string up to 200 characters, `""` if none), `cancelled` (boolean), `cancel_reason` (string, or null when not cancelled or no reason given), `places_taken`.
- `starts_at` is sent and returned in club time as ISO 8601 with no offset and no Z, for example `2027-05-01T08:00:00`. A value ending in Z or carrying an offset is refused with 400. Bad title, start or places is also 400.
- A new trip, or a start time moved by an edit, cannot be in the past. It is refused with 400: `The start time must be in the future.`
- `POST /trips` (organiser only) also accepts optional `meeting_point` and `contacts` (list of member ids of active organisers, default the creating organiser).
- `PATCH /trips/{id}` (organiser only) accepts title, start time, places, `meeting_point` and `contacts`, and answers 200 with the updated trip. It refuses contacts who are not active organisers. An organiser cannot edit a trip that has started or been cancelled (409 with a plain sentence).
- `contacts` is a list of member ids of active organisers. It is shown only to organisers. Replies to trip mail and the empty-place alert go to the contacts, or to `club_contact` if none is left. Any organiser can do anything on any trip.
- `POST /trips/{id}/cancel` (organiser only) takes `{}` or `{"reason": "<up to 500 characters>"}` and answers 200 with the trip.
  - Everyone going and waiting is emailed. The reason, if given, appears in the email. Without one the email simply says the trip is cancelled.
  - The trip stays in `GET /trips` with `cancelled: true`.
  - Its reminder is never sent and any open offers disappear.
  - Cancelling an already-cancelled trip is a plain 200 with no second round of mail. Cancelling a trip that has started is refused with 409.
- A cancelled trip cannot be signed up for, accepted or dropped out of. The 409 says it has been cancelled.
- Lowering places below the number already going removes nobody and emails nobody. The trip stays over-full and takes no more sign-ups. A drop-out moves nobody up until the trip is below the new number. Waiting positions still count from 1.
- Raising places moves the extra places to the waiting in order and emails each `moved_up`. Inside the late window they are offered to everyone waiting instead.
- A "trip changed" email goes out only when the title, start time or meeting point actually changes. It goes to everyone going and waiting, once per edit however many fields changed together. Changing only places or contacts sends no change mail.
- An unsent reminder is rescheduled to the new start time. If the reminder was already sent, the change email is enough.

## Trip views
- `GET /trips` shows upcoming trips, soonest first, cancelled ones included. Equal start times are ordered by id. `?include_past=true` also shows trips that have started. Any other value counts as not set.
- `GET /trips` can be filtered by a date range. The client gave no parameter names or other details, so choose sensible ones and document them in the README.
- Every trip returned to a logged-in person, in the list or alone, carries `me`: `{"status": "going" | "waiting" | "offered" | "none", "position": <integer, only when waiting>, "guest_name": <string, only when the member has a guest>}`. An organiser's `me` shows their own status too.
- Members:
  - A member with a place gets `going` as a list of `{"name": "Mary O."}`, including their own entry. A guest is its own entry, `{"name": "Guest of Mary O."}`. A member with a place does not get `going_count`.
  - A member without a place gets `going: []` and `going_count`, an integer equal to `places_taken`.
  - No member ever sees `waiting`, the waiting list or its length.
  - Name format: the first word of the name plus the first letter of the last word and a full stop. A one-word name is shown whole.
  - Members never see full names of others, or any phone number or email.
- Organisers: only `GET /trips/{id}` carries `going`, `waiting` and `contacts`. In the list every trip has just the common fields and `me`.
  - Each entry in `going` and `waiting` is `{"member_id", "name", "phone", "guest_name"}`, with `guest_name` `""` when none. A `waiting` entry also has `offered` (boolean, true while that person has an open offer).
- `places_taken` counts people with a place, a guest counting 2. It never includes the waiting list.

## Sign-up, drop-out and waiting list
- `POST /trips/{id}/signup` takes optional `member_id` (organiser only) and `guest_name`. It answers 200 `{"status": "going"}` or `{"status": "waiting", "position": n}`. When a guest is added to a going member the reply is `{"status": "going", "guest_name": "<name>"}`.
- When the trip is full or over-full, the person goes last on the waiting list. `position` counts from 1 among those waiting, with no gaps.
- Signing up when already going or waiting returns 200 with the current state, the same shape as the first reply. No second place is taken.
- `POST /trips/{id}/dropout` takes optional `member_id` (organiser only) and `guest_name`. After a full drop-out it answers 200 `{"status": "none"}`. After a guest-only drop-out or a repeat call it answers with the current state in the signup shape (`{"status": "none"}` for someone not signed up).
- Signing up for or dropping out of a trip that has started or been cancelled is refused with 409. The message is a plain sentence, for example `This trip has already started, so it can no longer be changed.` Existing members still show as going. There is no other deadline.
- No email is sent for an ordinary sign-up or for joining the waiting list.
- An organiser may sign a member up or drop them out with `member_id`.
  - An ordinary member sending `member_id` gets 403. A `member_id` that is unknown or switched off gets 404 and nothing is done.
  - The places limit still applies, so the member waits if the trip is full.
  - The member is emailed (`organiser_action`) naming the organiser and saying what happened: going, waiting at which position, or taken off the trip. It is sent even if the member is waiting.
- Members act only for themselves.

## Guests
- One named guest per trip (`guest_limit`), sent as `guest_name` (1 to 100 characters) on sign-up. The guest takes a place and counts 2 in `places_taken`.
- A guest can be added later with a second `POST /trips/{id}/signup` carrying `guest_name`. A member who is only waiting can add a guest, and the pair then wait together as one entry needing two places.
- A going member adding a guest when there is no spare place is refused with 409: `There is no room for a guest on this trip.` The member keeps their place and the guest does not wait.
- A member who already has a guest and signs up again with a different guest name gets 200 with their current state. The guest is not replaced.
- A drop-out carrying any `guest_name` removes only the guest, whatever name is given. With no guest it is a plain 200 with the current state. The freed place is passed on like any other.
- A guest leaves when the member leaves, and never holds a place alone. When both leave together, both places are freed and passed on one after the other by the normal rules.

## Promotion, offers and accept
- Outside the last `late_window_hours` (24) before the start, a freed place goes automatically to the first waiting person in strict first-come-first-served order. They are moved straight to going with nothing to confirm, and emailed `moved_up`. The email names the trip, gives its date and says how to drop out. There are no priorities.
- Inside the last 24 hours, a freed place (from a drop-out or raised places) is not given automatically.
  - Everyone waiting is emailed an `offered` mail that says to accept with `POST /trips/{id}/accept`. `me.status` shows `offered`.
  - The offer stays open until the trip starts. The first to accept gets the place.
  - One drop-out freeing several places offers all of them to everyone waiting. The first accepts take them in order of arrival, one place each, or two for a pair.
  - A late offer is sent once for each place that opens. A person already offered a place is not emailed again for the same free place.
  - Anyone offered who did not get it stays waiting in the same position. When the last open place is taken, each other person who was offered it gets a `place_gone` email.
  - There is no warning and no note to organisers for a late cancellation.
- `POST /trips/{id}/accept` takes `{}` from a member and answers 200 `{"status": "going"}`.
  - From someone already going it is 200 `{"status": "going"}`. The winner's repeat accept succeeds.
  - A late accept gets 409 with a plain `message` saying the place has gone.
  - From someone not waiting, or when no offer is open (outside the late window), it is refused with 409 and a plain sentence.
  - A member with a guest, when only one place is free, still gets the place without their guest. The reply is `{"status": "going", "guest_name": ""}`.
- Waiting pairs (member + guest):
  - When one place frees and a pair is first in line, the next single behind them gets it and the pair keeps first position.
  - If only pairs are waiting, the place is offered to them one at a time in waiting order. Each has `claim_hours` (24) to claim it and may take it without the guest. Unclaimed, it passes to the next.
- Exactly one person gets the last place.
- Empty-place alert: sent once per trip, to the trip's contacts (or `club_contact`), when a non-cancelled trip still has at least one free place `empty_place_alert_hours` (6) before the start, even if nobody is waiting. It is not sent again if the start is moved.

## Reminders
- One reminder per person with a place, on the calendar date `reminder_days` (2) before the start at `reminder_hour` (09:00) club time. It is not exactly 48 hours before.
- Reminders go only to members who are going, never to the waiting list. A guest gets no reminder in this build.
- The reminder states the meeting point (`still to be confirmed` when none is set) and the start time, and says how to drop out.
- Anyone who gets a place after the reminder time has passed, by signing up or moving up, gets the reminder at once, once. A person who moves up then gets the moved-up email and the reminder together, once.
- If a start change makes the reminder time already past and no reminder was sent for the trip yet, the going get it at once.
- Once a reminder has gone, no second one is sent to that person, even if the start moves later or the reminder time falls in the future again.
- If the server was off or the clock jumped over a reminder time, the reminder is sent on the next check for trips that have not started, once. Nothing is sent for a trip that has started. Each reminder is sent exactly once through restarts and clock jumps; sent-reminder records are persisted.

## Mail
- Kinds: `login`, `welcome`, `moved_up`, `offered`, `place_gone`, `changed`, `cancelled`, `organiser_action`, `empty_place_alert`, `reminder`. No other mail exists: nothing for sign-up or waiting, nothing to removed members, and no emails to organisers about sign-ups, drop-outs or full trips.
- Outbox files in `DATA_DIR/outbox/` are named `<6-digit running number>-<kind>.json`, for example `000001-login.json`. Fields: `to`, `subject`, `body`, `kind`, `reply_to`.
- `reply_to` is a list of email address strings. For mail about a trip it is the trip's contacts (or `club_contact`). For other mail it is `club_contact`, never an empty list. Mail comes from the club's own address.
- If sending fails, the action still succeeds and nothing is retried. The failed mail is written to `DATA_DIR/mail_failed/` as `<6-digit running number>-<kind>.json` with the outbox fields plus `error` (string) and `failed_at` (ISO 8601 UTC).
- `GET /mail/failures` (organiser only) answers 200 `{"failures": [{"to", "subject", "body", "kind", "reply_to", "error", "failed_at"}, ...]}`, oldest first.
- Wording comes from `templates/<kind>.txt` beside `server.py`, one file per kind. The first line is `Subject: <text>`, then a blank line, then the body.
- Allowed placeholders: `{club_name}`, `{name}`, `{title}`, `{when}`, `{meeting_point}`, `{reason}`, `{link}`, `{organiser}`, `{position}`, `{what_changed}`, `{dropout_help}`.
  - `{when}` reads like `Saturday 2 May 2027, 08:00` in club time, 24-hour `HH:MM`.
  - `{meeting_point}` reads `still to be confirmed` when none is set.
  - `{reason}` is empty when no reason was given.
- A missing template or an unknown placeholder makes the server refuse to start with one plain line.
- Mail carries the trip, its time and the recipient's own status. It never carries anyone else's phone number or email address.

## Export, import, log
- `GET /export` (organiser only) answers 200 with one JSON object: `version` (integer 1), `exported_at` (ISO 8601 UTC), `config` (the effective settings), `members`, `trips` (each with its `going`, `waiting` order, guests, offers and reminder-sent flag), `organiser_log` and `mail_failures`.
- A new server started with `IMPORT_FILE` and an empty `DATA_DIR` loads the export whole.
- `GET /log` (organiser only) lists the organiser log of organiser actions. Filtering and retention are parked below.
- A member's record is shown to them through `GET /members/{id}` by an organiser. Former members' records are kept with the club's history.

# Parked for later
- Repeating trips (weekly or every N days until a date, up to 52 times, all created up front) and copying a trip (keeps title, places, meeting point and contacts, with a new date).
- Membership expiry date, with sign-up blocked after it passes and a plain sentence saying the membership has expired.
- Per-member reminder preference (0 to 14 days ahead, or off, replacing the club default).
- Per-member "do not offer me a place less than N days before a trip" setting, with ineligible members skipped silently, keeping their position, and organisers able to override it and expiry.
- Per-member choice to hide their name from other members going (shown as "A member", still counted in `places_taken`).
- Text messages for late offers (outbox kind `sms`, `to` as the phone number, email only if no phone).
- Calendar files on trip emails (as an `attachments` field).
- A guest's own email address (`guest_email`) and the guest getting the reminder.
- Read-only committee role (a `role` on `POST /members` that an organiser can change, full names but no phone numbers).
- CSV download of who is going on one trip, and CSV import of members (organiser only, good rows added, bad rows reported, export cells starting `=`, `+`, `-`, `@` neutralised).
- Last-login view for organisers.
- Delivered and opened tracking per email, shown per member (written to the outbox counts as delivered, the sender can report opened or bounced, no tracking pixel).
- Trip difficulty grade and filtering the trip list by grade.
- Filtering the organiser log by member and by date, and keeping it for two years.
- Attendance marking after a trip and a per-member count of trips not turned up for.