# This ticket

## Scope and deployment
- Python 3, standard library only. `python3 server.py` starts it. It listens on the port in `PORT`.
- All data lives under `DATA_DIR`. Storage format is the builder's choice. Hashing tokens on disk and owner-only file permissions are also the builder's choice.
- JSON over HTTP. The endpoints and fields in `CONTRACT.md` keep their paths and shapes exactly. New fields and endpoints may be added without notice. There is no `/v1` versioning and there are no webhooks.
- It is one club on one server, with about 200 members, run as one process on one machine. There is no multi-instance handling.
- There is one language and one club-wide `timezone` for every trip and every member.
- If `DATA_DIR/now.txt` exists, its ISO 8601 UTC time is the current time. This includes the login rate limit.
- Data must survive the server being killed. A confirmed sign-up, waiting lists, sessions, login links and pending reminders all persist. Each reminder and each late-place email is sent exactly once.
- Operational events (sign-ups, promotions, emails sent, errors) go to stderr.
- There are no limits on trips or sign-ups per member. A member may be on overlapping trips.
- Members cannot view or edit their own details and cannot request erasure. Organisers keep member details.
- Nothing is ever erased. A member who leaves is switched off, not deleted, and trip history keeps them.
- Roles are fixed as member and organiser. There is no trip-leader role and no configurable permissions.
- There are no other integrations. `AUTH` and `MAIL_SENDER` are the only swap points.

## Startup, environment and config
- `ORGANISER_EMAIL` is required. If it is missing, the server stops with one plain line.
- If `ORGANISER_EMAIL` names a member who already exists, that member is left alone. Otherwise the organiser is created at startup.
- `AUTH` is `token` or `header`, default `token`. `header` is used only when set deliberately.
- `MAIL_SENDER` names a Python module with `send(message)`. When unset, the built-in module writes to `DATA_DIR/outbox/`.
- `IMPORT_FILE` is the path of a JSON file produced by `GET /export`. It is unset by default, which means no import.
- If `IMPORT_FILE` is given and `DATA_DIR` already holds data, or the file cannot be read, the server stops with one plain line and changes nothing.
- After an import, all sessions and unused login links are gone. Everyone logs in again by requesting a new link.
- `DATA_DIR/config.json` is a JSON object. Every key is optional and the file is read at start only.
- A missing file means all defaults.
- An invalid file stops the server with one plain line. Invalid values are:
  - negative numbers, decimals or text where a whole number is expected;
  - `reminder_hour` outside 0-23;
  - a `timezone` that is not an IANA name.
- Keys and defaults:
  - `club_name`: "Walking Club". It starts every email subject as "<club_name>: <subject>".
  - `timezone`: IANA name, default `Europe/London`. It follows daylight saving.
  - `reminder_days`: 2.
  - `reminder_hour`: 9.
  - `late_window_hours`: 24.
  - `guest_limit`: 1. It is the number of guests a member may bring on a trip. 0 stops guests.
  - `empty_place_alert_hours`: 6.
  - `claim_hours`: 24.
  - `club_contact`: email string, default the value of `ORGANISER_EMAIL`.
- Other values are fixed: login link life 7 days, session life 90 days, 3 login links per address per hour, title limit 200 characters.

## Errors
- Every refusal has the body `{"message": "<full plain sentence>"}`. A 400 also has `"field": "<name of the bad field>"`.
- 401: no login, an ended login, a login older than 90 days, or an unknown, expired or switched-off login link.
- 403: a member attempts an organiser-only action, or a member passes `member_id` for someone else.
- 404: the trip or member does not exist.
- 400: a missing or bad value, with the field named.
- 409: a clash with current state (duplicate email, last organiser, sign-up to a started or cancelled trip, and so on).

## Times
- `starts_at` input is ISO 8601 with any offset. A time with no offset is read as club time (`timezone`), so "9:00" means 9:00. Anything else is a 400.
- Every time in replies is shown in club time with the club's offset, for example `2027-05-01T09:00:00+01:00`.
- Date filters are `YYYY-MM-DD`, inclusive, and read in club time. A badly written date is a 400.

## Login and sessions
- `POST /login/request` takes an email. Addresses are compared ignoring case and spaces.
- The reply is always 200 `{}`. It is the same for a member, a stranger, a switched-off member, and a request past the rate limit.
- A mail is sent only for an active member and only within the limit. No member is created by a request.
- At most 3 links per address per hour are counted, including non-members. The hour is rolling, survives restarts and follows the server clock. There is no per-client cap and no organiser-sent link.
- A login link is valid for 7 days and can be used more than once. A new link does not cancel older ones.
- A session lasts 90 days.
- `POST /logout` is open to any logged-in caller with no body. It ends the session at once and returns 200 `{}`. It also returns 200 `{}` if the session had already ended.
- With `AUTH=header`, the `X-Member-Email` header identifies the member and no session token is needed.
  - A call whose header names no known member gets 401.
  - Switched-off members are still refused.

## Members (organiser only unless stated)
- `POST /members` takes `name` (required), `email` (required, valid-looking) and `phone` (optional). It also takes `organiser` (boolean). A duplicate email, compared ignoring case and spaces, is 409.
- Only organisers add members. An organiser can add other organisers.
- Adding a member sends a `welcome` email with their first login link. If that email cannot be written, the member is still added and the failure is listed in the failed mail.
- `PATCH /members/{id}` takes any of `name`, `phone` and `organiser`, and replies 200. Email cannot be changed.
- `GET /members` replies 200 `{"members": [...]}`, each with `id`, `email`, `name`, `phone`, `organiser` and `active`.
- `DELETE /members/{id}` switches a member off and replies 200 `{}`, with `active` false. The member is not deleted.
  - Their sessions and unused login links stop working at once.
  - Their places on future trips are freed and passed on by the normal rules, and waiting lists drop them too.
  - They get no mail.
  - Past or started trips still show them as going and nothing is freed.
  - Their address cannot be used for a new member.
  - Switching off twice returns 200 and changes nothing.
- Switching off or demoting the last organiser is 409 with a plain message. An organiser may switch themselves off unless they are the last organiser.
- `POST /members/{id}/activate` switches a member back on and replies 200. History is intact and old places are not restored. Activating an already-active member returns 200 and changes nothing.

## Trips
- Create and `PATCH /trips/{id}` are organiser only. Fields:
  - `title`: required, at most 200 characters.
  - `places`: a whole number of at least 1. A decimal, text or a value below 1 is a 400.
  - `starts_at`: must be in the future on create.
  - `meeting_point`: free text, required on create.
  - `contacts`: a list of organiser member ids. On create the default is the caller. It is changed with `PATCH /trips/{id}`.
- Every contact must be an active organiser, otherwise 400. Removing all contacts is allowed.
- Trips are returned with `cancelled`, `meeting_point`, `contacts`, `reply_to`, `reason` (only once cancelled), `places_taken` and `going_count`.
  - `going_count` equals `places_taken`.
  - `places_taken` counts only people with a place. A booking with a guest counts 2.
- `reply_to` lists the email of every contact. If there are none, it is `club_contact`.
- `GET /trips` lists upcoming trips, soonest first. Past trips are left out unless `include_past=true` (default false). Cancelled trips stay in the list with `cancelled: true`. `from` and `to` filter by date range, inclusive and in club time.
- Editing a cancelled or started trip is refused with 409. A start time in the past on edit is refused with 400.
- A change to the title or start time emails everyone going or waiting (kind `changed`), and the reminder follows the new time.
- A change that alters nothing returns 200 and sends no mail.
- A change to the places alone sends no change email. It emails only those moved up.
- Raising the places promotes waiting people by the normal rules, and each is emailed.
- Lowering the places below the number already going removes nobody.
  - The trip is over-full and a new sign-up goes onto the waiting list, not refused.
  - A drop-out promotes nobody until going is below the new number.
- `POST /trips/{id}/cancel` takes an optional `{"reason": "<text>"}`.
  - Everyone going or waiting is emailed (kind `cancelled`), including the reason if given.
  - No reminder goes for a cancelled trip.
  - A second cancel returns 200 and sends no mail.
  - Cancelling a started trip is refused with 409.
- Nobody can sign up for a cancelled trip.

## Sign-up, drop-out and waiting list
- `POST /trips/{id}/signup` and `/dropout` take an optional `member_id`. A member acts only for themselves. Organisers sign up like anyone.
- With `member_id`, an organiser signs a member up or drops them out. The reply has the same shape as when the member does it. The member is emailed (kind `by_organiser`) with the organiser's full name, the trip, when it is, and how to drop out.
- An organiser cannot sign up a switched-off member. Such a request is refused.
- A sign-up to a started or cancelled trip is refused with 409.
- A sign-up with a free place gives a place at once. Otherwise the member joins the back of the waiting list.
- Signing up again after dropping out goes to the back of the waiting list. A free place is taken at once like any sign-up.
- The member is emailed to confirm: `signup` if going, `waiting` with their position if waiting.
- Signing up when already going or waiting returns 200 with the current state, including any waiting position. It sends no mail.
- Dropping out returns the member's `dropout` confirmation email. Dropping out when not signed up returns 200 and sends no mail.
- Dropping out after the trip has started is refused with 409. The message says the trip has started and the member still shows as going.
- When a waiting member drops out, everyone behind moves up one position silently.
- Guests:
  - The sign-up body takes `guest_name`.
  - A booking with a guest takes 2 places and the number of guests is capped by `guest_limit`.
  - Adding a guest later is a second sign-up with `guest_name`.
  - `dropout` with `"guest_only": true` removes only the guest, the freed place is passed on like any other, and the member gets a `guest_removed` email.
  - A normal dropout removes the member and the guest.
- Promotion outside the last-24-hours window is automatic to the first person waiting, in strict order. They get a `promoted` email that names the trip, gives its date and says how to drop out.

## Late window and single-place offers
- Within the last `late_window_hours` hours (default 24) before the start, nobody is promoted automatically.
  - When a place frees, everyone waiting is emailed an offer (kind `offer`), each time a place frees.
  - The first to call `POST /trips/{id}/accept` gets the place. Accept replies 200 `{"status": "going"}`.
  - The offer stays open until someone accepts or the trip starts.
  - A new sign-up in the window joins the waiting list and also gets the offer. It does not take the place.
  - When the place is taken, everyone else offered it is emailed that it has gone (kind `offer_taken`).
  - A late or second accept is 409 with a message saying plainly that the place has gone. They stay waiting.
  - Accept by someone not on the waiting list, or when no place has been offered, is 409 with a plain message. They are not added to anything.
- Single-place case: when exactly one place is free and only member-plus-guest bookings are waiting, the place is offered to them one at a time, in order.
  - Each has `claim_hours` (default 24) to claim it, and may take it without the guest.
  - If unclaimed, it passes to the next.
  - Claiming uses `POST /trips/{id}/accept`.
- If the server was down when a late-place email was due, it is sent on restart as long as the trip has not started.

## Member view of a trip
- `me` appears on `GET /trips/{id}` and in each item of `GET /trips`: `{"status": "going"|"waiting"|"offered"|"none", "position": <number, only when waiting>}`, plus `guest` (`{"name"}` or null).
- People offered a place in the late window see `offered`. Everyone else waiting sees `waiting`. A member who is offered a place sees only their own state.
- A member with a place gets `going` on `GET /trips/{id}`: a list of `{"name": "Mary O."}` for the others going (first name and initial). A one-word name is shown whole.
- A member without a place gets no list, only `going_count`. Members never see the waiting list or its length.
- Organisers see `going` and `waiting` entries with `member_id`, full `name`, `phone` and `guest_name` (the guest's name or null). They also see the waiting list length.

## Reminders
- There is one reminder per trip per person who has a place (waiting people get none). It is sent `reminder_days` before the start at `reminder_hour` club time.
- It states the meeting point and the start time and says how to drop out.
- If someone gets a place after the reminder time has passed (late sign-up, promotion, a trip created or moved close to the start), the one reminder is sent to them at once, one time.
- If the server was down when a reminder was due, it is sent on restart as long as the trip has not started. Each reminder goes exactly once.
- When a trip's start moves, the reminder follows the new time.

## Empty-place alert
- When a trip that is not cancelled still has a free place `empty_place_alert_hours` (default 6) before its start, an `empty_place` email goes once to the trip's contacts. If none are left, it goes to `club_contact`.

## Email
- Every email is plain text. The subject is "<club_name>: <subject>". Replies go to the trip's contacts through `reply_to`. No other members' details appear in any mail.
- The default sender writes one JSON file per mail in `DATA_DIR/outbox/` with `to`, `subject`, `body`, `kind`, `reply_to` (list of addresses) and `sent_at` (ISO 8601 UTC). Outbox files are kept forever.
- `MAIL_SENDER`'s `send(message)` gets the same dict as the outbox file.
- Kinds: `login`, `reminder`, `welcome`, `signup`, `waiting`, `dropout`, `promoted`, `offer`, `offer_taken`, `changed`, `cancelled`, `guest_removed`, `by_organiser`, `empty_place`.
- Each kind has its own file at `templates/<kind>.txt`, in a `templates/` folder beside `server.py`.
  - The first line is `Subject: ...`, then a blank line, then the body.
  - Placeholders are `{club_name}`, `{member_name}`, `{trip_title}`, `{trip_start}`, `{meeting_point}`, `{organiser_name}`, `{reason}`, `{position}`, `{dropout_help}` and `{login_link}`.
  - A missing template uses built-in wording and the problem is logged.
  - An unknown placeholder is left as written and logged.
- If a mail cannot be written, or `send` raises, the error is logged to stderr and the action still succeeds.
  - The failed mail is stored complete and kept for good, with no retry and no resend.
  - It is included in the export.
- `GET /mail/failures` (organiser only) replies 200 `{"failures": [{"to", "subject", "kind", "time", "error"}]}`, oldest first, with login links replaced by "[link hidden]".

## Organiser log
- `GET /log` (organiser only) replies 200 `{"log": [{"at", "by", "action", "member", "trip_id"}]}`. `by` and `member` are email addresses. It records organiser actions.

## Export and import
- `GET /export` (organiser only) replies 200 with one JSON document with top-level keys `members`, `trips`, `signups`, `waiting`, `log` and `mail_failures`.
- A new or upgraded server starts from that file with `IMPORT_FILE`, keeping all data.
- The one non-developer volunteer who runs it needs only `GET /export`, `IMPORT_FILE`, `config.json` and `templates/`, with no code changes.

# Parked for later

- Membership expiry: `membership_expires` on `POST /members` and `PATCH /members/{id}`, the sign-up block with its message, organisers unable to bypass it, expired members skipped in waiting-list promotion while keeping their position, and expired members keeping their places.
- Last login: `last_login` per member on `GET /members`, visible to organisers.
- Difficulty `grade` on trips (easy, moderate, hard; optional), including in trip create, edit and replies.
- The `grade` filter on `GET /trips`.
- Per-member reminder setting `reminder_days` (1-14, 0 for off, null for the club value).
- Per-member `min_offer_days` ("do not offer me a place less than N days before a trip"), including skipping such members without mail.
- `PATCH /me` for a member's own settings.
- Read-only committee role: `role` field (member, organiser, committee) on `POST /members`, `PATCH /members/{id}` and `GET /members`, with full names and no phone numbers.
- Member `show_name` setting to hide their name from other members, shown as "A member".
- Calendar file on trip emails, and the calendar-removal instruction on cancellation emails.
- Repeating trips (`repeat` on create, weekly or fortnightly with an end date, maximum 52, local start time kept across clock changes).
- `POST /trips/{id}/copy`.
- Attendance marking (`POST /trips/{id}/attendance`), the per-member `no_shows` count, and the `attendance` key in the export.
- `GET /trips/{id}/going.csv`.
- CSV bulk member upload (`POST /members/import`).
- Guest email address (`guest_email`) and the reminder to the guest.
- Text message (kind `sms`) for late offers.
- Delivered/opened tracking: the `delivered` and `opened` mail fields, and the per-member `mail` status on `GET /members`.
- `GET /log` filters by member and date, and the two-year retention of entries.