# Build record: walking club trip service

## Platform and running
- Python 3, standard library only. `python3 server.py` starts it.
- It listens on the port in `PORT` and keeps all data under `DATA_DIR`.
- JSON over HTTP. The endpoints the tests call are in `CONTRACT.md`. Its existing paths and fields stay exactly as they are. New fields and endpoints may be added without notice.
- There is no versioning (no `/v1`) and no webhooks.
- One club, about 200 members, one server process on one machine. Multiple instances sharing `DATA_DIR` need not be handled.
- If `DATA_DIR/now.txt` exists, its ISO 8601 UTC time is the current time. This applies everywhere: reminders, windows, expiry, rate limit, session and link age.
- Trips, sign-ups, waiting lists, sessions, login links and pending reminders survive a crash or kill. A confirmed sign-up survives the server being killed. Each reminder and late-place email is sent exactly once.
- Storage format is the developer's choice. Hashing tokens on disk and owner-only file permissions are also the developer's choice.
- Operational events (sign-ups, promotions, emails, errors) go to stderr.
- Outbox files are kept forever.
- Roles are fixed: member, organiser, committee. There is one language and one club-wide `timezone` for all trips and members.
- No other systems are connected. `AUTH` and `MAIL_SENDER` are the only swap points.

## Environment variables
- `PORT`, `DATA_DIR`: as above.
- `ORGANISER_EMAIL`: required. If missing, the server stops with one plain line. It names the first organiser. If that person already exists, they are left alone.
- `AUTH`: `token` (default) or `header`. `header` is used only when set deliberately.
  - It trusts the `X-Member-Email` header and needs no session token.
  - A call whose header names no known member gets 401.
  - Switched-off members are refused.
  - Expiry still blocks only sign-up.
- `MAIL_SENDER`: names a Python module with `send(message)`. The default is the built-in module that writes to `DATA_DIR/outbox/`.
  - `message` is the same dict as the outbox file.
  - A raised exception is recorded as a failed mail and the action still succeeds.
- `IMPORT_FILE`: path of a JSON file produced by `GET /export`. Unset means no import.
  - If it is given and `DATA_DIR` already holds data, or the file cannot be read, the server stops with one plain line and changes nothing.
  - After an import, all sessions and unused login links are gone. Everyone logs in again by requesting a new link.

## config.json
- The file is `DATA_DIR/config.json`, a JSON object, read at start only. Every key is optional.
- A missing file means all defaults.
- An invalid file stops the server with one plain line. Invalid means:
  - a negative number, a decimal or text where a whole number is needed
  - `reminder_hour` outside 0–23
  - a `timezone` that is not an IANA name
- Keys and defaults:
  - `club_name`: "Walking Club". It starts every email subject as "<club_name>: <subject>".
  - `timezone`: IANA name, default `Europe/London`. It follows daylight saving.
  - `reminder_days`: 2.
  - `reminder_hour`: 9.
  - `late_window_hours`: 24.
  - `guest_limit`: 1. This is how many guests a member may bring on a trip. 0 stops guests.
  - `empty_place_alert_hours`: 6.
  - `claim_hours`: 24.
  - `club_contact`: default is the value of `ORGANISER_EMAIL`.
- Fixed values, not configurable:
  - login link life: 7 days
  - session life: 90 days
  - login-link rate limit: 3 per address per hour
  - title length: 200
  - repeat cap: 52 trips

## Errors
- Every refusal has the body `{"message": "<full plain sentence>"}`. A 400 also has `"field": "<name of bad field>"`.
- 401: no login, an ended login, or a login older than 90 days. The message says they need to log in again.
- 403: a member does something organiser-only, or the committee tries to change anything.
- 404: a trip or member does not exist.
- 400: a missing or bad value, with the message naming the field.
- 409: a clash with current state. Examples are a duplicate email, the last organiser, a sign-up to a started trip, a started-trip drop-out, and attendance before start.

## Auth and sessions
- `POST /login/request` always returns 200 `{}`, with the same status and body for:
  - members
  - strangers
  - switched-off members (no mail sent)
  - requests past the limit
- No member is created by a login request. Only organisers add members.
- Rate limit: at most 3 links per address per rolling hour. Addresses that are not members count too. The limit survives restarts and follows the server clock. Past the limit the reply is the normal 200 and no mail goes out.
- There is no extra per-client cap and no organiser-sent link.
- Login links are valid 7 days and can be used more than once. A new link does not cancel older ones.
- A link that is unknown, expired, or belongs to a switched-off member is refused with 401 and a plain message.
- Sessions last 90 days.
- `POST /logout`: any logged-in caller, no body. It ends the session at once and returns 200 `{}`. It also returns 200 `{}` if the session has already ended.
- A member with an expired membership can still request a link, log in, see trips and drop out.
- Email addresses are compared ignoring case and spaces.

## Members
- `POST /members` (organiser only):
  - `name` is required.
  - `email` must look valid.
  - `phone` is optional.
  - `role` is "member" (default), "organiser" or "committee". If both `role` and `organiser` are sent, `role` wins.
  - `membership_expires` is `YYYY-MM-DD` or null (default null). Null means never expires. The last day itself is still valid.
  - A duplicate email is refused with 409.
- Adding a member sends a `welcome` email with their first login link. If that mail cannot be written, the member is still added and the failure is listed.
- `POST /members/import` (organiser only):
  - The body is CSV text with the header `email,name,phone,role,membership_expires`.
  - Reply 200 `{"added": n, "skipped": [{"line": n, "reason": "..."}]}`.
  - Good rows are added. Bad rows are skipped and reported.
- `GET /members` (organiser only) returns 200 `{"members": [...]}`. Each entry has `id`, `email`, `name`, `phone`, `role`, `organiser`, `active`, `membership_expires`, `show_name`, `reminder_days`, `min_offer_days`, `last_login` (ISO 8601 UTC or null), `no_shows` (whole number), and `mail` (`{"delivered": <count>, "opened": null}`).
- `PATCH /members/{id}` (organiser only): any of `name`, `phone`, `role`, `membership_expires`. Reply 200. Email cannot be changed.
- `DELETE /members/{id}` (organiser only) switches the member off. It returns 200 `{}` and `active` becomes false. Nobody is deleted and there is no erasure.
  - Sessions and unused links stop working at once.
  - The member is taken off every future trip, waiting lists included. Freed places are passed on by the normal rules. They get no mail.
  - Past and already-started trips still list them as going, and nothing is freed.
  - Switching off twice returns 200 and changes nothing.
  - An organiser may switch themselves off or demote themselves unless they are the last active organiser. Doing that to the last organiser returns 409 with a plain message.
  - The address cannot be used for a new member.
- `POST /members/{id}/activate` (organiser only): no body, 200.
  - History is intact. Old places are not restored.
  - Activating an already-active member returns 200 and changes nothing.
- Expiry:
  - An expired member cannot sign up. The refusal is 409, for example "Your membership has expired, so you cannot sign up for trips."
  - Places they already hold are kept.
  - Organisers cannot get round expiry or sign up a switched-off member. That is refused.
- `PATCH /me` (any logged-in member) takes `show_name`, `reminder_days` and `min_offer_days`. Reply 200 with all three. Anything outside the allowed values is refused with 400.
  - `show_name`: boolean, default true.
  - `reminder_days`: whole number 1–14, 0 for off, or null to use the club value (default null).
  - `min_offer_days`: whole number 0–60, default 0. It means "do not offer me a place less than N days before a trip."
- Members cannot see or edit their other details. Organisers keep those.

## Roles and visibility
- Committee members log in like anyone. They see every trip with full names of those going and waiting, but no phone numbers (phone is null). They can change nothing; any change gets 403.
- Organisers see full names and phones, always, even when a member hides their name.
- A member sees only their own sign-up state on trips. Only organisers and the committee see the waiting list and its length.
- A member with a place sees the others going as `going`, a list of `{"name": "Mary O."}`.
  - A member who hides their name (`show_name` false) appears as "A member" and still counts in the number going.
  - A one-word name is shown whole.
- A member without a place gets no list, only `going_count`.
- A member who is offered a place sees only their own state.
- Organisers can add and remove organisers.
- Organisers sign up like anyone. A member acts only for themselves.

## Trips
- Fields on every trip returned:
  - `id`, `title`, `starts_at`, `places`
  - `places_taken` and `going_count` (the same number)
  - `cancelled`, `meeting_point`, `grade` (null if unset), `contacts`, `reply_to`
  - `reason` (only once cancelled)
  - `me`
- `places_taken` counts only people with a place. A booking with a guest counts 2.
- Create (organiser only):
  - `title` is required, at most 200 characters.
  - `places` is a whole number ≥ 1. A decimal, text or a value below 1 gets 400.
  - `starts_at` must be in the future at creation.
  - `meeting_point` is free text and required.
  - `grade` is optional: "easy", "moderate" or "hard".
  - `contacts` is a list of organiser member ids. It defaults to the creating organiser. It must be active organisers and not empty on create, otherwise 400.
  - `repeat`, on create only and optional, is `{"every": "week" or "fortnight", "until": "YYYY-MM-DD"}`. It is inclusive of the end date, and all trips are created together.
  - More than 52 trips in one go is refused.
  - Each repeat keeps the same local start time across clock changes. Each trip has its own reminders.
  - The reply is 201 `{"id": <first id>, "ids": [<every new id>]}`. `ids` is present with one entry even without `repeat`.
- Times:
  - Input is ISO 8601 with any offset. A time with no offset is read as club time, so "9:00" means 9:00.
  - A badly formed time gets 400.
  - Every time in trip replies is shown in club time with the club offset, for example `2027-05-01T09:00:00+01:00`.
  - Mail `sent_at` and `last_login` are UTC.
- `PATCH /trips/{id}` (organiser only):
  - It edits the fields above plus `contacts`.
  - Editing a cancelled or already-started trip is refused.
  - A start time in the past on edit is refused.
  - Contacts that include a non-active-organiser are refused with 400. An empty `contacts` list is allowed on PATCH.
  - `reply_to` lists the contacts' emails. With no contacts it is `[club_contact]`.
  - A change that alters nothing returns 200 and sends no mail.
  - A change of title or start time emails everyone going or waiting (kind `changed`), and the reminder follows the new time.
  - A change of only the places sends no change mail. Only those moved up are emailed.
- `GET /trips`:
  - It lists upcoming trips, soonest first, cancelled ones included with `cancelled: true`.
  - Past trips are left out unless `include_past=true` (default false).
  - Filters: `from` and `to` (`YYYY-MM-DD`, inclusive, read in club time; a bad date gets 400) and `grade`.
  - Each item has `me`.
- `GET /trips/{id}`: the trip with `me`, plus the lists described under Roles and visibility.
- `me` is `{"status": "going"|"waiting"|"offered"|"none", "position": <number, only when waiting>, "guest": {"name"} or null}`.
- Organiser and committee `going` and `waiting` entries have `member_id`, `name`, `phone` and `guest_name` (the guest's name or null).
- `POST /trips/{id}/copy` (organiser only):
  - The body is `{"starts_at": "..."}`. It must be in the future, otherwise it is refused.
  - The reply is 201 `{"id": ...}`.
  - It carries over title, places, meeting point, grade and contacts, but no sign-ups. The copy has its own reminders.
- `POST /trips/{id}/cancel` (organiser only):
  - Optional body `{"reason": "<text>"}`.
  - Everyone going or waiting is emailed (kind `cancelled`). The email includes the reason if given and tells the phone calendar to remove the trip.
  - No reminder goes for a cancelled trip. The trip stays listed with `cancelled: true` and nobody can sign up.
  - Cancelling twice returns 200 and sends no mail again.
  - Cancelling a started trip is refused.
- `GET /trips/{id}/going.csv` (organiser only): `text/csv`, header `name,phone,email`, one row per person going, guests included.

## Sign-up, drop-out and waiting list
- `POST /trips/{id}/signup` and `/dropout` take an optional `member_id` (organiser acting for a member).
  - The reply shape is the same as the contract's, whoever calls.
  - A member acts only for themselves.
- Signup takes optional `guest_name` and optional `guest_email`.
  - Adding a guest later is a second sign-up with `guest_name`.
  - Exceeding `guest_limit` is refused.
  - A guest with their own email also gets the reminder.
- Dropout with `"guest_only": true` removes only the guest. The freed place is passed on like any other.
- Sign-up to a started or cancelled trip is refused with 409.
- A sign-up when places are free gets a place at once. When the trip is full or over-full it joins the back of the waiting list.
- Signing up again when already on (going or waiting) returns 200 with the current state, including waiting position, sends no mail and changes nothing.
- Dropping out when not signed up returns 200 and sends no mail.
- Dropping out after the trip has started is refused with a plain `message` saying the trip has started, and the member still shows as going.
- Someone who drops out and signs up again goes to the back of the waiting list, or gets a free place at once.
- There is no limit on trips or sign-ups per member, and overlapping trips are allowed.
- When a waiting member drops out, those behind move up silently with no mail.
- When a place frees (drop-out, guest removal, switch-off, raised places), outside the late window the first waiting person who fits is promoted automatically, in order, and emailed (kind `promoted`).
  - The mail names the trip, its date and how to drop out.
  - A waiting member with an expired membership, or one whose `min_offer_days` makes the trip too close, is skipped without mail and keeps their position.
  - Raising places promotes by the same rules, each person emailed.
  - Lowering places below the number going removes nobody. The trip is over-full, takes no more places, and a drop-out moves nobody up until it is below the new number. New sign-ups go to the waiting list.
- Late window (trip starts within `late_window_hours`, default 24):
  - Nobody is auto-promoted. When a place frees, every eligible waiting member is emailed an offer (kind `offer`), and also receives a text (see Mail). Their `me.status` is `offered`. Other waiting members see `waiting`.
  - The offer stays open until someone accepts or the trip starts.
  - A new sign-up in the window joins the waiting list and gets the offer too.
  - Everyone waiting is emailed again each time a place frees.
  - `POST /trips/{id}/accept` (member, `{}` body) returns 200 `{"status": "going"}` for the first accepter.
  - A late or second accept gets 409 with a message saying plainly the place has gone, and they stay waiting.
  - Accept by someone not waiting, or when no place is offered, is 409 and adds them to nothing.
  - Once the place is taken, everyone else who was offered it is emailed that it has gone (kind `offer_taken`).
- Claim case: one single place is free and only member-plus-guest bookings are waiting.
  - The place is offered to them one at a time, in order.
  - Each has `claim_hours` (default 24) to claim it and may take it without the guest.
  - Unclaimed, it passes to the next.
- Organiser acting on a member:
  - An organiser can sign a member up or drop them out with `member_id`. The member is emailed (kind `by_organiser`), and the mail names the organiser by full name, the trip, when, and how to drop out.
  - Self sign-up is emailed to confirm going (`signup`) or waiting position (`waiting`).
  - Self drop-out is emailed a short confirmation (`dropout`).
  - Removing a guest only is emailed (`guest_removed`).
- Organisers are not emailed about ordinary sign-ups or drop-outs.

## Reminders and alerts
- One reminder per person with a place (guests with their own email too), never to waiting people.
- It is sent `reminder_days` (default 2) before the trip at `reminder_hour` (default 9) club time.
- A member's own `reminder_days` overrides the club value. 0 means no reminder at all, even if signed up late.
- The reminder states the meeting point and start time, and says how to drop out.
- If sign-up, promotion or a trip creation or move happens after the reminder time has passed, the one reminder goes at once, one time.
- Moving a trip reschedules its reminder.
- After downtime, a missed reminder or late-offer email is sent on restart if the trip has not started. Each is sent exactly once.
- Empty-place alert: when a place is still empty `empty_place_alert_hours` (default 6) before the start of a non-cancelled trip, one email (kind `empty_place`) goes once to the trip's contacts.

## Attendance and history
- `POST /trips/{id}/attendance` (organiser only) with `{"member_ids": [..]}` names those who turned up.
  - It is 409 before the trip has started, can be repeated to correct, and only people going can be marked.
  - Reply 200 `{"attended": [..]}`.
- Anyone going and not named is a no-show, but only once an organiser has marked that trip. Cancelled trips count for nobody.
- The no-show count and last login are seen only by organisers, on `GET /members`. They cannot be reset and block nothing.

## Mail
- Each email is one JSON file in `DATA_DIR/outbox/`. Fields: `to`, `subject`, `body`, `kind`, `reply_to` (list), `calendar` (iCalendar text or null), `sent_at` (UTC), `delivered` (true once the sender accepted it), `opened` (always null).
- There is no tracking image and no callback. Delivered status is kept with the mail.
- Trip emails carry a calendar file. Email is plain text and contains no other members' details. Replies go to the trip's contacts through `reply_to`. The subject starts with the club name.
- Kinds: `login`, `reminder`, `welcome`, `signup`, `waiting`, `dropout`, `promoted`, `offer`, `offer_taken`, `changed`, `cancelled`, `guest_removed`, `by_organiser`, `empty_place`, `sms`.
- Text message: a late offer is also written as an outbox file with kind `sms`, `to` the member's phone number and a short body. No real text service is used.
- Templates: one file per kind at `templates/<kind>.txt`, in a `templates/` folder beside `server.py`.
  - The first line is `Subject: ...`, then a blank line, then the body.
  - Placeholders are `{club_name}`, `{member_name}`, `{trip_title}`, `{trip_start}`, `{meeting_point}`, `{organiser_name}`, `{reason}`, `{position}`, `{dropout_help}` and `{login_link}`.
  - A missing template falls back to built-in wording and is logged.
  - An unknown placeholder is left as written and logged.
- If an email cannot be written or the sender raises, the failure is logged to stderr and the action still succeeds. There is no automatic retry and no resend.
- `GET /mail/failures` (organiser only): 200 `{"failures": [{"to", "subject", "kind", "time", "error"}]}`, oldest first. Login links show as "[link hidden]" in the listing. The stored mail stays complete. Failures are kept for good.

## Log, export and import
- `GET /log` (organiser only): query `member` (member id), `from`, `to` (`YYYY-MM-DD`, inclusive, club time).
  - Reply `{"log": [{"at", "by", "action", "member", "trip_id"}]}`, where `by` and `member` are email addresses.
  - Entries older than two years are dropped.
- `GET /export` (organiser only): one JSON document with top-level keys `members`, `trips`, `signups`, `waiting`, `attendance`, `log`, `mail_failures`. A new or upgraded server starts from it with `IMPORT_FILE`, keeping all data.
- The volunteer who runs the server is not a developer. Config values live in `DATA_DIR/config.json` and wording in `templates/`, so neither needs code changes.