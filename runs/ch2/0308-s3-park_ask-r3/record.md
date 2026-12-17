# This ticket

## Scope and environment
- Python 3, standard library only. `python3 server.py` starts the server.
- It listens on the port in `PORT`. All data lives under `DATA_DIR`, and that folder is the whole backup.
- JSON over HTTP. Endpoint shapes not restated here are as in `CONTRACT.md`.
- Club size is about 200 members. There are no limits on places per trip or on the number of trips.
- One club per installation. Nothing is public: no public listings and no webhooks.
- If `DATA_DIR/now.txt` exists, its content (ISO 8601, UTC) is the current time. Otherwise the real time is used.
- Request bodies over 64 KB are refused with 413.
- Corrupt data files at start-up: the server refuses to start and prints one plain line.
- Browsers on any web address may call the API (CORS). Endpoints have no version prefix.
  - `OPTIONS` on any path answers 204 with no body and needs no login.
  - Every reply carries `Access-Control-Allow-Origin: *`.
  - Allowed headers are `Authorization, Content-Type`. Allowed methods are `GET, POST, PATCH, DELETE, OPTIONS`.
- `GET /health` answers 200 `{"status": "ok"}`.
- Cleanup of expired sessions, old tokens and sent-reminder records is the builder's choice. It must not break the exactly-once reminder rule.

## Settings and start-up
- `DATA_DIR/config.json` holds the settings below. A missing file or a missing key takes the default. A bad file or an unknown timezone stops the server with one plain line.

| Key | Default | Notes |
|---|---|---|
| `timezone` | `"Europe/London"` | IANA name, shifts with daylight saving. Called "club time". |
| `reminder_days` | 2 | integer |
| `reminder_hour` | 9 | integer, 0 to 23 |
| `empty_place_alert_hours` | 6 | number |
| `late_window_hours` | 24 | number |
| `guest_limit` | 1 | integer, guests per member per trip |
| `claim_hours` | 24 | number |
| `login_base_url` | `"https://club.example/login"` | The login mail link is this value + `?token=<token>`. |
| `club_name` | `"The Walking Club"` | |
| `club_contact` | value of `ORGANISER_EMAIL` | One email address string. Used when a trip has no contacts left. |

- Login-link validity (7 days) and session length (90 days) are fixed and are not settings.
- `ORGANISER_EMAIL`: that organiser is created on first start. Their name is the part of the address before the `@`, they have no phone, and they get no welcome mail. They log in by requesting a link like anyone else.
- `MAIL_SENDER` names a Python module with `send(message)`. `message` is a dict with the same fields as an outbox file. If unset, the default is the built-in module `mail_outbox`, which writes to `DATA_DIR/outbox/`.
- `IMPORT_FILE` is a path to a JSON file produced by `GET /export`. It is read only at start-up and only when `DATA_DIR` is empty. Otherwise the server stops with one plain line. It is normally unset.
- Templates are checked at start-up (see Mail).

## Errors
- Every refusal is `{"message": "<plain sentence>"}` with no other field. This covers unknown paths (404), unsupported methods (405), unreadable JSON (400) and bodies over 64 KB (413).
- Status codes:
  - 400 bad input.
  - 401 not logged in.
  - 403 not allowed.
  - 404 not found.
  - 409 the trip's or member's current state rules the request out (started, cancelled, place gone, duplicate).
- No session, or an ended or unknown one: 401 `Please log in again.`
- A member attempting an organiser-only action: 403 `Only organisers can do that.` The reply does not reveal whether the thing asked about exists.
- Sensible validation and size limits are applied. Every refusal message is readable by a member.

## Login, sessions, logout
- `POST /login/request` always answers 200 `{}`. The answer is identical for a member, a non-member, a switched-off member, a mail sent or not sent, and a limit hit.
  - No usable email address (empty or not shaped like an address): 400.
  - A well-formed non-member address gets 200 and no mail.
  - A switched-off member gets 200 and no mail.
- Every request from a member sends a fresh link (`login` mail). Earlier links keep working until their own 7 days are up.
- Login links last 7 days and can be used more than once.
  - An unknown, garbled, expired or switched-off-member link gets 400 or 401 per `CONTRACT.md`, with the message `This login link has expired. Please ask for a new one.`
- Rate limit: at most 3 links per email address per rolling hour.
  - The address is compared ignoring case and spaces.
  - Non-member addresses are counted.
  - Every request counts, including ones that send nothing.
  - Over the limit, no mail is sent and the reply is unchanged. There is nothing per IP.
- Sessions last 90 days.
- `POST /logout` ends only that session. It answers 200 `{}`, also when the session is already dead or ended.
- Login links and sessions are stored only as hashes. Data files are readable only by the server's user (mode 0600).

## Members
- Record shape: `{"id", "name", "email", "phone", "organiser", "active"}`. `phone` is `""` when none is held. `active` is false for a switched-off member.
- Validation:
  - Name 1 to 100 characters.
  - Email valid and up to 254 characters, stored lower-case and trimmed.
  - Phone optional, up to 30 characters, made of digits, spaces and `+ - ( )`.
- Email is unique among active members, compared ignoring case and spaces. A duplicate of an active member is refused with 409 `There is already a member with that email address.`
- `POST /members` (organiser only) takes `name`, `email`, optional `phone` (default `""`) and optional `organiser` (default false). It answers 201 `{"id": ...}`.
  - The new member gets a `welcome` mail with their first login link.
  - Re-adding a removed member's address brings back the old record and old id and answers 201. It updates name and phone to the new details, makes the member active again, keeps their past trips, and sends a new welcome mail.
- `GET /me` (any logged-in person) answers 200 `{"id", "name", "email", "phone", "organiser"}`.
- `GET /members/{id}` (organiser only) answers the member record. A non-organiser gets 403 `Only organisers can do that.`
- `GET /members` (organiser only) answers 200 `{"members": [<record>, ...]}`, ordered by id, including switched-off members.
- `PATCH /members/{id}` (organiser only) takes any of `name`, `phone`, `email`, `organiser` (boolean) and answers 200 with the updated record.
  - Unknown id: 404.
  - An email held by another active member: 409.
  - A new organiser, or one losing the role, takes effect at once on sessions already open.
  - On an email change the old address is not told and no link is sent. Links go to the new address and current sessions keep working.
- Members can see their own details only. Organisers change them.
- `DELETE /members/{id}` (organiser only) switches the member off and answers 200 `{}`. A member who is already switched off also gets 200 and nothing changes.
  - The member is not deleted. Past trips still show them, and their record is kept.
  - They can no longer log in. Their sessions and outstanding links stop at once, and their link requests behave like a non-member's.
  - They get no email.
  - Their places on future trips are freed and passed on by the normal rules, including the late-window offer rule. Their guest on those trips leaves with them.
  - If they are waiting on a trip, they drop off the list and everyone behind moves up one position.
  - An organiser removing themselves has their session ended at once.
  - Removing or demoting the last remaining organiser is refused with 409 `The club must always have at least one organiser.`
  - A removed or demoted organiser drops out of every trip's `contacts`.
- An organiser can make another organiser through `POST /members` with `organiser` true, and can take the role away through `PATCH`.
- Members act only for themselves, except as described under Organiser actions on behalf of a member.

## Trips
- Create with `POST /trips` (organiser only):
  - `title`: 1 to 200 characters.
  - `starts_at`: required. See Times.
  - `places`: a whole number of at least 1.
  - `meeting_point`: optional text, up to 200 characters.
  - `contacts`: optional list of member ids of active organisers. The default is the creating organiser.
  - Anything else invalid gets 400.
- A new trip, or a start time moved by an edit, cannot be in the past. It is refused with 400 `The start time must be in the future.`
- `PATCH /trips/{id}` (organiser only) accepts `title`, `starts_at`, `places`, `meeting_point` and `contacts`, and answers 200 with the updated trip.
  - `contacts` that are not active organisers are refused.
  - A trip that has started or been cancelled cannot be edited. This is refused with 409 and a plain sentence.
  - Any organiser can do anything on any trip.
- A trip returned anywhere carries the contract fields plus `meeting_point` (string, `""` if none), `cancelled` (boolean) and `cancel_reason` (string, or null when not cancelled or no reason was given), and `me`.
- `places_taken` counts people with a place, with a guest counting 2. It never includes the waiting list.
- An organiser's `GET /trips/{id}` also carries `contacts` (list of member ids). Members do not see `contacts`.
- `me` is `{"status": "going" | "waiting" | "offered" | "none", "position": <integer, only when waiting>, "guest_name": <string, only when the member has a guest>}`.
  - Every trip returned to a logged-in person has `me`, in the list and alone. An organiser's `me` shows their own status.
  - `position` counts from 1 among those waiting, with no gaps.
- `GET /trips`:
  - Shows upcoming trips, soonest first, with equal start times ordered by id. Cancelled trips are included, with `cancelled: true`.
  - `?include_past=true` also returns trips that have started. Any other value counts as not set.
  - The list can be filtered by a date range on the trip's start. Use `from` and `to` as dates in club time, both inclusive, unless `CONTRACT.md` names them differently. The filter can be combined with `include_past`.
  - The list carries only the common trip fields and `me`, never `going`, `waiting` or `contacts`.
- `GET /trips/{id}` views:
  - Member with a place: `going` is a list of `{"name": "Mary O."}`. A guest is its own entry `{"name": "Guest of Mary O."}`. The member's own entry is included. There is no `going_count`.
  - Member without a place: `going` is `[]` and the trip carries `going_count` (the same number as `places_taken`).
  - No `waiting` field is ever sent to a member, and members never see the waiting list or its length.
  - Name format: first word of the name plus the first letter of the last word and a full stop. A one-word name is shown whole.
  - Organiser: each entry in `going` and `waiting` is `{"member_id", "name", "phone", "guest_name"}`, with `guest_name` `""` when none. Each `waiting` entry also has `offered` (boolean, true while that person has an open offer). Full names and phone numbers are for organisers only.
  - On the member's own entry, organisers see the guest as `guest_name`.
- `POST /trips/{id}/cancel` (organiser only) takes `{}` or `{"reason": "<up to 500 characters>"}` and answers 200 with the trip.
  - It sends a `cancelled` mail to everyone going and waiting. With a reason, the reason appears in the mail. Without one, the mail simply says the trip is cancelled.
  - The trip stays in `GET /trips` with `cancelled: true`.
  - Its reminder is never sent and any open offers disappear.
  - Cancelling an already-cancelled trip is a plain 200 with no second round of mail. Cancelling a trip that has started is refused with 409.
- A cancelled trip cannot be signed up for, accepted, or dropped out of. The 409 message says it has been cancelled.

## Times
- `starts_at` is given and returned as club-local ISO 8601 with no offset and no Z, for example `2027-05-01T08:00:00`. A value ending in Z or carrying an offset is refused with 400. "9:00" means 9:00 in club time.
- `now.txt` is still read as UTC.
- Times in mail are 24-hour `HH:MM`, formatted like `Saturday 2 May 2027, 08:00` in club time.
- A "late window" trip is one that starts within `late_window_hours` (24) of now.

## Sign-up, drop-out, waiting list
- Sign-up is `POST /trips/{id}/signup`. It takes optional `member_id` (organiser only) and `guest_name`.
  - Reply 200 `{"status": "going"}` or `{"status": "waiting", "position": n}`.
  - When a guest is added to a going member: `{"status": "going", "guest_name": "<name>"}`.
  - A full or over-full trip puts the person last on the waiting list.
- Drop-out is the drop-out endpoint in `CONTRACT.md`. It takes optional `member_id` (organiser only) and `guest_name`.
  - Reply 200 `{"status": "none"}` after a full drop-out.
  - After a guest-only drop-out or a repeat call, it returns the member's current state in the signup shape (`{"status": "none"}` for someone not signed up).
- Signing up or dropping out of a trip that has started or been cancelled is refused with 409.
  - Example for started: `This trip has already started, so it can no longer be changed.`
  - Existing members still show as going.
  - There is no other deadline.
- Repeats are not errors. Signing up while already going or waiting, or dropping out when not signed up, returns 200 with the current state, including waiting and position, the same as the first reply. No second place is taken.
- Outside the late window, a freed place goes automatically to the first person waiting.
  - They move straight to going, with no confirmation, and get a `moved_up` mail.
  - The mail names the trip, gives its date, and says how to drop out.
  - Promotion is strictly first come, first served. There are no priorities and no limits per member.
- Inside the late window (last 24 hours), a freed place is not given automatically. Everyone waiting is offered it.
  - They get an `offered` mail saying to accept with `POST /trips/{id}/accept`, and their `me.status` shows `offered`.
  - The first to accept gets the place.
  - The offer stays open until the trip starts.
  - An offer is sent once for each place that opens. A person already offered is not emailed again for the same free place.
  - This applies to every way a place frees: drop-out, guest removal, raised places, removed member.
  - A drop-out inside the last 24 hours has no warning and no note to organisers.
- Raising `places`: the extra places go to the waiting in order, each person emailed `moved_up`. Inside the late window they are offered to everyone waiting instead.
- Lowering `places` below the number going:
  - Nobody is removed and nobody is emailed.
  - The trip stays over-full and takes no more sign-ups. New sign-ups wait.
  - A drop-out moves nobody up until `places_taken` is below the new `places`.
  - Waiting positions still count from 1.
- `POST /trips/{id}/accept` (member, body `{}`):
  - Success is 200 `{"status": "going"}`. Already going is also 200 `{"status": "going"}`.
  - Not waiting, or no offer open (outside the late window): 409 with a plain sentence.
  - Too late, because the place has gone: 409 with a plain `message` saying the place has gone. The winner's repeat accept succeeds.
  - Those who were offered but did not get a place stay waiting in the same position. When the last open place is taken, each other person who was offered it gets a `place_gone` mail.
  - When one drop-out frees several places in the late window, all waiting are offered and the first accepts take them in order of arrival, one place each, or two for a pair.
- Exactly one person gets the last place, even with simultaneous requests.

## Guests
- One named guest per trip per member (`guest_limit`, default 1). A guest takes a place and counts 2 in `places_taken`. A guest never holds a place alone.
- `guest_name` is 1 to 100 characters. It is sent on the sign-up, or added later with a second `POST /trips/{id}/signup` carrying `guest_name`.
- A member who is only waiting can add a guest. The pair then wait together as one entry needing two places.
- A going member adding a guest when the trip has no spare place is refused with 409 `There is no room for a guest on this trip.` The member keeps their own place and the guest does not wait.
- A member who already has a guest and signs up again with a different guest name gets 200 with their current state. The guest is not replaced.
- A drop-out carrying any `guest_name` removes only the guest, whatever name is given. If there is no guest, it is a plain 200 with the current state.
  - The freed place is passed on like any other.
- When a member leaves, their guest leaves with them. Both places are freed and passed on one after the other by the normal rules.
- Pairs on the waiting list:
  - When one place frees and a pair is first in line, the next single behind gets it and the pair keeps first position. An empty seat is worse than a skipped turn.
  - If only pairs are waiting, the place is offered to them one at a time in waiting order.
  - Each pair has `claim_hours` (24) to claim it, and may take it without the guest. Unclaimed, it passes to the next waiting entry. The pair keeps its position.
  - A pair offered a single place accepts it through `POST /trips/{id}/accept`. They get the place without their guest, and the reply is `{"status": "going", "guest_name": ""}`.
  - In the late window, a member with a guest can accept a single free place the same way.
- Guests have no email address of their own in this ticket. They get no mail.

## Organiser actions on behalf of a member
- An organiser can sign a member up, or drop them out, by sending `member_id`.
  - The places limit still applies, so the member waits if the trip is full.
  - The member gets an `organiser_action` mail naming the organiser and saying what happened: going, waiting at which position, or taken off the trip. It is sent even if the member is waiting.
  - An organiser can also remove a member's guest (guest-only drop-out) with `member_id`.
- An ordinary member sending `member_id` is refused with 403.
- A `member_id` that is unknown or switched off is refused with 404, and the action is not carried out.
- Organiser actions are recorded in the organiser log (see Log and export).

## Reminders and empty-place alert
- One reminder per trip per person, at `reminder_hour` (09:00) club time on the calendar date `reminder_days` (2) before the start date. It is not exactly 48 hours before.
- The reminder goes only to members with a place, never to the waiting list. It states the meeting point and the start time, and says how to drop out.
  - With no meeting point, it says the meeting point is still to be confirmed.
- Anyone who gets a place after the reminder time has passed (by signing up or moving up) gets the reminder at once, once. Someone who moves up then gets the `moved_up` mail and the reminder together, once.
- Start moved:
  - If the reminder has not been sent, it goes at the right time for the new start.
  - If the move puts the reminder time in the past and no reminder was sent for the trip yet, the going get it at once.
  - If the reminder was already sent, there is no second reminder, even if the reminder time falls in the future again. The `changed` mail is enough.
- Restarts and clock jumps never send a reminder twice. If the server was off or the clock jumped over a reminder time, the reminder is sent on the next check for trips that have not started, once. Nothing is sent for a trip that has started.
- Empty-place alert (`empty_place_alert` mail):
  - Sent once per trip, to the trip's contacts or `club_contact`.
  - It is sent when a trip that is not cancelled still has at least one free place `empty_place_alert_hours` (6) before the start, even if nobody is waiting.
  - It is not sent again if the start is moved.

## Trip change mail
- A `changed` mail goes to everyone going and waiting, once per edit however many fields changed together.
- It is sent only when the title, start time or meeting point actually changes. Changing only places or contacts sends no change mail.

## Mail
- Mail kinds: `login`, `welcome`, `moved_up`, `offered`, `place_gone`, `changed`, `cancelled`, `organiser_action`, `empty_place_alert`, `reminder`.
- There is no mail for an ordinary sign-up, for joining the waiting list, or for a member being removed. No mail goes to organisers about sign-ups, drop-outs or full trips, apart from the empty-place alert to contacts.
- Each outbox file is `DATA_DIR/outbox/<6-digit running number>-<kind>.json`, for example `000001-login.json`. Fields: `to`, `subject`, `body`, `kind`, `reply_to`.
  - `reply_to` is a list of email address strings. For mail about a trip it is the trip's contacts, or `club_contact` if none is left. For other mail it is `club_contact`, never an empty list.
  - Mail comes from the club's own address.
- Mail never carries anyone else's phone number or email address. It carries the trip, its time and the recipient's own status.
- Templates are `templates/<kind>.txt` beside `server.py`, one per kind. The first line is `Subject: <text>`, then a blank line, then the body.
  - Allowed placeholders: `{club_name}`, `{name}`, `{title}`, `{when}`, `{meeting_point}`, `{reason}`, `{link}`, `{organiser}`, `{position}`, `{what_changed}`, `{dropout_help}`.
  - `{meeting_point}` reads `still to be confirmed` when none is set. `{reason}` is empty when no reason was given.
  - A missing template, or any other placeholder name, stops the server at start-up with one plain line.
- If sending fails, the action still succeeds and nothing is retried.
  - The failed mail is written to `DATA_DIR/mail_failed/<6-digit running number>-<kind>.json`, with the outbox fields plus `error` (string) and `failed_at` (ISO 8601 UTC).
  - `GET /mail/failures` (organiser only) answers 200 `{"failures": [{"to", "subject", "body", "kind", "reply_to", "error", "failed_at"}, ...]}`, oldest first.
- There is no other log of emails or errors. The outbox files are enough and need no cleaning up.

## Persistence
- The server handles one request at a time.
- Every change is saved to disk before replying, by writing to a temporary file and renaming it. A kill cannot leave half a file.
- A confirmed sign-up survives the server being killed, and the waiting order stays intact.
- Trips, sign-ups, waiting lists, sessions, login tokens, offers and sent-reminder state all survive restarts.
- Whether storage sits behind a replaceable layer is the builder's choice.

## Log and export
- `GET /log` (organiser only) lists the log of organiser actions, covering actions organisers take on members and trips, including actions on behalf of a member.
  - Filtering it by member and date is parked.
- `GET /export` (organiser only) answers 200 with one JSON object with the keys:
  - `version` (integer 1)
  - `exported_at` (ISO 8601 UTC)
  - `config` (the effective settings)
  - `members`
  - `trips` (each with its `going`, `waiting` order, guests, offers and reminder-sent flag)
  - `organiser_log`
  - `mail_failures`
- A new server started with `IMPORT_FILE` and an empty `DATA_DIR` loads the export whole.
- Names and phone numbers must never be exposed publicly. `GET /export` is the only way out.

# Parked for later

- Repeating trips (weekly or every N days until a date, up to 52 occurrences, all created up front, each its own trip) and copying a trip (keeps title, places, meeting point and contacts, with a new date).
- Membership expiry date per member, with sign-up blocked after it passes and a plain sentence saying the membership has expired.
- Per-member reminder preference: days ahead from 0 to 14 replacing the club default, or reminders off. Moved-up emails still go out.
- Per-member "do not offer me a place less than N days before a trip" setting. An ineligible waiting member is skipped silently and keeps their position, and an organiser acting on their behalf can override both this and membership expiry.
- Text message for a late offer of a place, written to the outbox as kind `sms` with `to` as the phone number. A member with no phone gets the email only.
- Calendar file on trip emails, as an `attachments` field in the mail.
- A guest's own email address (`guest_email`), shown to organisers, with the guest receiving the reminder too.
- Per-member choice to hide their name from other members going. A hidden member shows as "A member" and still counts in `places_taken`.
- Read-only committee role: a `role` on `POST /members` that an organiser can change. It can see every trip and who is going, sees full names but no phone numbers, and changes nothing. Each person has one role, and role changes apply at once.
- Organiser CSV download of who is going on one trip for printing. Export cells starting with `=`, `+`, `-` or `@` are neutralised.
- Organiser CSV import of many members at once. It adds good rows and reports bad ones, and is organiser-only.
- Organisers seeing when each member last logged in.
- Tracking whether each email was delivered and opened, shown to organisers per member. Written to the outbox counts as delivered, the sender can report opened or bounced, and there is no tracking pixel.
- Filtering the organiser log (`GET /log`) by member and by date, and keeping it for two years.
- Trip difficulty grade, with the trip list filterable by grade.
- Organiser marking who turned up after a trip, with a per-member count of trips they did not turn up for.
- A short README with plain start, stop, upgrade and restore steps for the club's non-technical volunteers. Restore means putting the `DATA_DIR` folder back, or starting a fresh server with `IMPORT_FILE` set to an export.