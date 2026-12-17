# This ticket

## Runtime, settings and deployment
- Python 3, standard library only. `python3 server.py` starts it. It listens on `PORT` and keeps all data under `DATA_DIR`.
- JSON over HTTP. The endpoint paths and fields in `CONTRACT.md` stay exactly as they are. New fields and endpoints may be added to replies without notice. There are no webhooks and no versioning.
- If `DATA_DIR/now.txt` exists, its ISO 8601 UTC time is the current time. Every time-based rule uses it, including the login-link rate limit.
- One server process on one machine, for one club of about 200 members.
- All data survives a crash or kill: trips, sign-ups, waiting order, sessions, login links, pending reminders and late-offer emails. A confirmed sign-up survives the server being killed. Storage choice is up to the developer. Hashing tokens and owner-only file permissions are also up to the developer.
- `ORGANISER_EMAIL` is required. If it is missing, the server stops with one plain line. At startup, if that address does not exist as a member, an active organiser is created for it. If the address already exists, that member is left alone.
- `AUTH` environment variable is `token` (default) or `header`.
  - `header` is used only when set deliberately. It trusts the `X-Member-Email` header, needs no session token, and refuses switched-off members.
  - A call whose header names no known member gets 401.
- `MAIL_SENDER` environment variable names a Python module with `send(message)`. When unset, the built-in module writes to `DATA_DIR/outbox/`. `send` is given the same dict that is written to the outbox file.
- `IMPORT_FILE` environment variable is the path of a JSON file produced by `GET /export`. It is unset by default, meaning no import.
  - If it is given and `DATA_DIR` already holds data, or the file cannot be read, the server stops with one plain line and changes nothing.
  - After an import, all sessions and unused login links are gone, so everyone logs in again by requesting a new link.
- Operational events (sign-ups, promotions, mail sent, errors) go to stderr. Outbox files are kept forever.
- The server runs from one non-developer volunteer. Values live in `DATA_DIR/config.json` and wording lives in `templates/`, so neither needs code changes.

### config.json
- File is `DATA_DIR/config.json`, a JSON object, read at start only. Every key is optional. A missing file uses the defaults.
- Keys and defaults:
  - `club_name`: "Walking Club".
  - `timezone`: IANA name, `Europe/London`. It follows daylight saving.
  - `reminder_days`: 2.
  - `reminder_hour`: 9, in club time.
  - `late_window_hours`: 24.
  - `guest_limit`: 1.
  - `empty_place_alert_hours`: 6.
  - `claim_hours`: 24.
  - `club_contact`: email string, default the value of `ORGANISER_EMAIL`.
- An invalid file stops the server with one plain line. Invalid means:
  - a negative number, a decimal or text where a whole number is needed;
  - `reminder_hour` outside 0-23;
  - a `timezone` that is not an IANA name.
- All other values are fixed.
- There is one language and one club-wide timezone for every trip and member.

## Errors
- Every refusal body is `{"message": "<full plain sentence>"}`. A 400 also has `"field": "<name of the bad field>"`.
- 401: no login, an ended login, or a login older than 90 days. The message says they need to log in again.
- 403: a member tries something only organisers may do.
- 404: the trip or member does not exist.
- 400: a missing or bad value. The message names the field.
- 409: a clash with current state, such as a duplicate email, the last organiser, or a sign-up to a started trip.

## Roles and members
- Roles in this ticket are member and organiser. Organiser is set with the `organiser` flag.
- `POST /members` is organiser only.
  - It needs `name` and a valid-looking `email`. `phone` is optional. `organiser` is optional.
  - Emails are compared ignoring case and spaces. A duplicate email is refused with 409.
  - Only organisers add members. An organiser can add other organisers.
  - The new member gets a welcome email (kind `welcome`) with their first login link. If that mail cannot be written, the member is still added and the failure is listed with the failed mail.
- `GET /members` is organiser only. It returns 200 `{"members": [...]}`, each with `id`, `email`, `name`, `phone`, `organiser`, `active`.
- `PATCH /members/{id}` is organiser only. It takes `name` and `phone` and returns 200. Email cannot be changed.
- `DELETE /members/{id}` is organiser only. It switches the member off, not deletes them, and returns 200 `{}`. `active` becomes false.
  - Their sessions and unused login links stop working at once. They get no mail.
  - They are taken off every future trip, waiting lists included. Freed places are passed on by the normal rules.
  - Trips that have already started keep them listed as going, and nothing is freed.
  - Past trips still show them.
  - Switching off twice returns 200 and changes nothing.
  - An organiser may switch themselves off, unless they are the last active organiser.
  - Switching off or demoting the last organiser is refused with 409 and a plain message.
  - The email address cannot be used for a new member.
- `POST /members/{id}/activate` is organiser only, has no body and returns 200.
  - It switches the member back on with history intact. Old places are not restored.
  - Activating an already-active member returns 200 and changes nothing.
- Members cannot see or edit their own details, and there is no erasure. Organisers keep members' details.

## Login and sessions
- `POST /login/request` takes an email and always replies 200 `{}`. The reply is identical for members, strangers, switched-off members, and requests past the rate limit. The login-link endpoint paths are as in `CONTRACT.md`.
  - A member gets a login-link email (kind `login`). A stranger or switched-off member gets no mail. No member is ever created by this call.
  - At most 3 links per address per hour, counting non-member addresses. The limit uses a rolling hour, survives restarts and follows the server clock. A fourth request gets the normal 200 and no mail. No extra cap and no organiser-sent link.
- A login link is valid for 7 days and can be used more than once. A new link does not cancel older ones.
  - An unknown link, an expired link, or a link of a switched-off member is refused with 401 and a plain message.
- A session lasts 90 days.
- `POST /logout` is for any logged-in caller, with no body. It ends the session at once and returns 200 `{}`. Logging out with an already ended session also returns 200 `{}`.

## Trips
- Create and `PATCH /trips/{id}` fields:
  - `title`: required, at most 200 characters.
  - `starts_at`.
  - `places`: a whole number of at least 1. A decimal, text or a value below 1 is refused with 400.
  - `meeting_point`: free text, required on create.
  - `contacts`: list of organiser member ids. Default on create is the caller.
- Times:
  - `starts_at` accepts ISO 8601 with any offset. A time with no offset is read as club time, so "9:00" means 9:00. Anything else is refused with 400.
  - Every time in replies is shown in club time with the club's offset, for example `2027-05-01T09:00:00+01:00`.
  - On create, the start must be in the future.
- Contacts:
  - Contacts that are not active organisers are refused with 400. An empty list on create is refused with 400.
  - Removing all contacts with PATCH is allowed.
  - `reply_to` lists the email addresses of all contacts. If none are left, it is `[club_contact]`.
- Every trip returned shows `id`, `title`, `starts_at`, `places`, `cancelled`, `meeting_point`, `contacts`, `reply_to`, `reason` (only once cancelled), `places_taken` and `going_count` (the same number as `places_taken`).
  - `places_taken` counts only people with a place. A booking with a guest counts 2.
- `GET /trips`:
  - Lists upcoming trips, soonest first. Past trips are left out unless `include_past=true` (default false).
  - Cancelled trips stay in the list with `cancelled: true`.
  - `from` and `to` are dates like 2027-05-01, inclusive, read in club time. A badly written date is refused with 400.
- Editing:
  - Editing a cancelled or started trip is refused with 409. A start time in the past on edit is refused with 400.
  - A change that alters nothing returns 200 and nobody is emailed.
  - A change to title or start time emails everyone going or waiting (kind `changed`), and the reminder follows the new time.
  - A change only to places emails nobody about the change itself, only those moved up.
  - Raising places moves waiting people up by the normal rules, each emailed.
  - Lowering places below the number already going removes nobody. The trip is over-full and a new sign-up goes onto the waiting list. A drop-out moves nobody up until going is below the new number.
- `POST /trips/{id}/cancel` is organiser only, with optional body `{"reason": "<text>"}`.
  - Everyone going or waiting is emailed (kind `cancelled`), including the reason if given. No reminder goes for a cancelled trip.
  - The trip stays listed with `cancelled: true`, and nobody can sign up for it.
  - Cancelling twice returns 200 and nobody is emailed again. Cancelling a started trip is refused with 409.
- Overlapping trips are allowed. There is no limit on trips or sign-ups per member.

## Sign-up, drop-out, waiting list
- `POST /trips/{id}/signup` and `POST /trips/{id}/dropout`: a member acts only for themselves. An organiser can sign up or drop out a member with `member_id`. The reply has the same shape either way, and the member is emailed (kind `by_organiser`) naming the organiser by full name, the trip, when, and how to drop out. Organisers sign up like anyone.
  - An organiser signing up a switched-off member is refused with 409.
- A sign-up with free places makes the member going at once. A full trip puts them on the waiting list, at the back.
  - Sign-ups to started or cancelled trips are refused with 409.
  - Signing up when already going or waiting returns 200 with the current state, including waiting position. No mail is sent.
- Own sign-up emails the member (kind `signup` if going, kind `waiting` with their position if waiting).
- Drop-out emails the member a short confirmation (kind `dropout`).
  - Dropping out when not signed up returns 200 with no mail.
  - Dropping out after the trip has started is refused with a plain `message` saying the trip has started, and they still show as going.
  - Dropping out and signing up again puts them at the back of the waiting list, or gives them a place at once if one is free.
  - If a waiting member drops out, those behind move up one position silently, with no mail.
- Promotion when a place frees (drop-out, switch-off, guest removed, places raised): the first waiting booking that fits the free places is promoted automatically in order and emailed (kind `promoted`). The mail names the trip, gives its date and says how to drop out.
- Guests:
  - A sign-up may carry `guest_name`. The guest counts as a place, so the booking counts 2 in `places_taken`.
  - `guest_limit` is how many guests a member may bring on a trip (default 1). 0 stops guests. Over the limit is refused with 409.
  - Adding a guest later is a second sign-up with `guest_name`.
  - A dropout with `"guest_only": true` takes only the guest off. The member stays, the freed place is passed on like any other, and the member is emailed (kind `guest_removed`).
  - Waiting bookings with a guest are shown with `guest_name`.
- Late window (`late_window_hours`, default 24, before the start):
  - A freed place is not promoted automatically. Everyone waiting is emailed (kind `offer`), and the first to call `POST /trips/{id}/accept` gets it.
  - The offer stays open until someone accepts or the trip starts. Everyone waiting is emailed each time a place frees.
  - A new sign-up does not take the place. They join the waiting list and get the offer too.
  - Those it was offered to see `offered` in `me`. Everyone else waiting sees `waiting`.
  - Accept replies 200 `{"status": "going"}`.
  - As soon as the place is taken, everyone else who was offered it is emailed that it has gone (kind `offer_taken`).
  - A late or second accept gets 409 with a plain `message` saying the place has gone, and they stay waiting.
  - Accept by someone not on the waiting list, or when no place has been offered, is 409 with a plain message and adds them to nothing.
  - If the server was down when a late-offer email was due, send it on restart while the trip has not started. Each is sent exactly once.
- Claim rule (`claim_hours`, default 24): when a single place is free and only bookings with a guest are waiting, the place is offered to them one at a time, in order.
  - Each has `claim_hours` to claim it with `POST /trips/{id}/accept`, and may take it without the guest.
  - Unclaimed, it passes to the next.
- Empty-place alert: when a trip that is not cancelled still has a free place `empty_place_alert_hours` (default 6) before its start, the trip's contacts are emailed once (kind `empty_place`).

## What members and organisers see
- `GET /trips/{id}` and each item of `GET /trips` have `me`: `{"status": "going"|"waiting"|"offered"|"none", "position": <number, only when waiting>}`, plus `guest` (`{"name"}` or null).
- Member with a place: `going` is a list of `{"name": "Mary O."}` (first name and initial; a one-word name shown whole). Member without a place: no list, only `going_count`.
- Members never see the waiting list or its length. A member who is offered a place sees only their own state.
- Organisers see `going` and `waiting` lists with `member_id`, `name` (full), `phone` and `guest_name` (guest's name or null).
- Phone numbers and full names are for organisers only.

## Email
- Plain text. Subject is "<club_name>: <subject>". Replies go to the trip's contacts through `reply_to`. Emails contain no other members' details.
- Kinds: `login`, `reminder`, `welcome`, `signup`, `waiting`, `dropout`, `promoted`, `offer`, `offer_taken`, `changed`, `cancelled`, `guest_removed`, `by_organiser`, `empty_place`.
- Outbox file fields: `to`, `subject`, `body`, `kind`, `reply_to` (list), `sent_at` (ISO 8601 UTC), `delivered` (true once the sender accepted it).
- Organisers are not emailed about ordinary sign-ups or drop-outs.
- Reminder:
  - One reminder per person with a place, `reminder_days` before the start at `reminder_hour` club time. It states the meeting point and start time and says how to drop out.
  - If the reminder time has already passed when someone signs up or is promoted, or when a trip is created or moved, the reminder goes at once, one time.
  - If the server was down when a reminder was due, send it on restart while the trip has not started. Each reminder is sent exactly once.
- Templates: one file per kind at `templates/<kind>.txt`, in a `templates/` folder beside `server.py`.
  - First line `Subject: ...`, then a blank line, then the body.
  - Placeholders `{club_name}`, `{member_name}`, `{trip_title}`, `{trip_start}`, `{meeting_point}`, `{organiser_name}`, `{reason}`, `{position}`, `{dropout_help}`, `{login_link}`.
  - A missing template uses built-in wording and logs the problem. An unknown placeholder is left as written and logged.
- A failed mail (file cannot be written, or `send` raises) is logged and the action still succeeds. There is no retry and no resend.
  - The failure is kept for good, with the stored mail complete.
- `GET /mail/failures` is organiser only. It returns 200 `{"failures": [{"to", "subject", "kind", "time", "error"}]}`, oldest first, with login links replaced by "[link hidden]".

## Export and log
- `GET /export` is organiser only. It returns 200 with one JSON document with top-level keys `members`, `trips`, `signups`, `waiting`, `log`, `mail_failures`. A new or upgraded server starts from it with `IMPORT_FILE`, keeping all data.
- `GET /log` is organiser only. It returns 200 `{"log": [{"at", "by", "action", "member", "trip_id"}]}`, with `by` and `member` given as email addresses.

# Parked for later

- Membership expiry (`membership_expires` on `POST /members`, `PATCH /members/{id}`, and `GET /members`), blocking sign-up after expiry with the message "Your membership has expired, so you cannot sign up for trips.", skipping expired waiting members in promotion, and expiry under `AUTH=header`.
- Read-only committee role and the `role` field ("member", "organiser", "committee") on `POST /members`, `PATCH /members/{id}` and `GET /members`.
- `PATCH /me` and the member settings it holds: `show_name` (hidden names appear as "A member"), per-member `reminder_days` (0 off, 1-14), and `min_offer_days` ("do not offer me a place less than N days before a trip", with skipping without mail).
- Organisers seeing each member's last login (`last_login`).
- No-show count (`no_shows`) on `GET /members`.
- Marking attendance with `POST /trips/{id}/attendance` and the `attendance` key in the export.
- Per-member mail delivered/opened tracking (`mail` on `GET /members`, "opened" left empty and the `opened` mail field).
- Difficulty `grade` (easy, moderate, hard) on trips and the `grade` filter on `GET /trips`.
- Repeating trips (`repeat` on create, weekly or fortnightly until an end date, up to 52 trips, `ids` list in the reply).
- Copying a trip with `POST /trips/{id}/copy`.
- Calendar file attached to trip emails, and the cancellation email telling the phone calendar to remove the trip (`calendar` mail field).
- Guest's own email (`guest_email`) and the guest getting the reminder.
- Late offer of a place also sent as a text message (kind `sms`, outbox file to the member's phone).
- CSV bulk member upload with `POST /members/import`.
- CSV printable list of who is going with `GET /trips/{id}/going.csv`.
- `GET /log` filters by member and date, and the two-year retention.