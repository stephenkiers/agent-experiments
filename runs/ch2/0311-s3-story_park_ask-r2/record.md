# This ticket

## Scope and environment
- The service is Python 3, standard library only. `python3 server.py` starts it.
- It serves one club only (Walking Club, about 200 members, sized for up to 2,000). There is one set of members, trips, settings and organisers.
- It runs as one process on one machine. Several instances sharing `DATA_DIR` are not supported.
- It is JSON over HTTP, back end only, polled by the screen builders. There are no webhooks and no `/v1` prefix. Paths and request/response shapes for the tested endpoints are as in `CONTRACT.md`.
- Environment variables:
  - `PORT`, `DATA_DIR` and `ORGANISER_EMAIL` are required.
  - `IMPORT_FILE`, `MAIL_SENDER`, `AUTH` and `ALLOWED_ORIGIN` are optional.
  - `AUTH` takes `link` or `header` and defaults to `link`.
- The first organiser is created at startup from `ORGANISER_EMAIL`.
- If `DATA_DIR/now.txt` exists, its ISO 8601 UTC time is the current time. The clock may jump.
- Login link lifetime (7 days), session lifetime (90 days) and the link-request limit (3 per address per hour) are fixed in code, not settings.
- Replies only ever gain new fields. Existing fields are never renamed or removed. There is no version marker in replies.
- Members cannot edit their own details or delete their own data. They ask an organiser.
- There is no limit on trips per member, so overlapping trips are allowed.
- Trip rules (such as the rule for lowering places) sit in one place in the code. Extra optional trip or member fields (such as price or emergency contact) can be added later.
- Login code is in its own module, so another login method can be added later without changing member accounts or paths.
- CORS:
  - Replies send `Access-Control-Allow-Origin` with the value of `ALLOWED_ORIGIN`.
  - An OPTIONS preflight is answered 204 with `Access-Control-Allow-Headers: Authorization, Content-Type` and `Access-Control-Allow-Methods: GET, POST, PATCH, DELETE`.
  - No other system reads or writes the API.

## Storage and durability
- All data is in one SQLite database at `DATA_DIR/club.db`, via Python's `sqlite3`, with `journal_mode=WAL` and `synchronous=FULL`.
- Every change is committed before the reply is sent, so a confirmed sign-up survives the server being killed.
- A single lock wraps each change, so the last place can never go to two people.
- `DATA_DIR/outbox/` holds mail files. `DATA_DIR/config.json` holds the club settings.
- Nothing is erased when a member is removed.

## Export and import
- `GET /export` (organisers) returns one JSON document: `{"format": "club-export-1", "members": [], "trips": [], "signups": [], "log": [], "mail_failures": [], "reminders_sent": []}`. It leaves out login tokens and sessions.
- If the server starts with `IMPORT_FILE` set and no `club.db` in `DATA_DIR`, it loads the document into a new database. Everyone then asks for a new login link.
- If `IMPORT_FILE` is set and `club.db` already exists, the server refuses to start with a clear message.
- A planned stop of up to one weekend is acceptable for moving to a bigger machine or database.

## Config (`DATA_DIR/config.json`)
- Keys are `timezone`, `reminder_days`, `reminder_hour`, `late_window_hours`, `guest_limit`, `empty_place_alert_hours`, `claim_hours`, `club_contact` and `club_name`.
- Defaults apply when the file is missing or a key is absent:
  - timezone "Europe/London"
  - reminder_days 2
  - reminder_hour 9
  - late_window_hours 24
  - claim_hours 24
  - guest_limit 1
  - empty_place_alert_hours 6
  - club_name "Walking Club"
  - club_contact "info@club.example"
- The server refuses to start with a clear message when the file is invalid JSON or holds a bad value (for example hour 25 or an unknown timezone).
- `claim_hours` is read and validated. Late offers have no deadline other than the trip start.
- All times in the API (alongside the UTC value) and in emails are shown in the club's time zone.

## Login, sessions and roles
- `POST /login/request` takes an email and always replies 200 `{"ok": true}`.
  - A member's email gets an email with subject "Your login link".
  - A non-member's email, or a removed member's, gets no email.
  - The token never appears in the reply.
- Email addresses are compared ignoring case and spaces.
- Login emails are limited to 3 per email address per rolling 60 minutes.
  - Non-member addresses count towards the limit.
  - Only login requests count.
  - When held back, the reply is the same 200 `{"ok": true}` and no email is sent.
- Login email body (plain text): "Hello Anna, open this link to log in: https://club.example/login?token=abc123 The link works for 7 days. If you did not ask for it, you can ignore this email."
- A login link is a random token stored only as a SHA-256 hash. It works for 7 days and can be used more than once. A new request does not cancel older links.
- `POST /login` with an unknown, mistyped or older-than-7-days link returns 401 "That login link is not valid or has expired." A removed member opening an earlier link gets the same 401 and message.
- A successful login creates a session lasting 90 days. It is a random 32-byte token sent as `Authorization: Bearer <session>`, stored only as a SHA-256 hash.
- A call with no session, an unknown session or a session older than 90 days returns 401 "Please log in again."
- `POST /logout` (any logged-in person) replies 200 `{"ok": true}` and ends only that session at once. The next call with it gets the 401 above.
- Removing a member stops their login links and sessions immediately.
- `AUTH=header`:
  - A call is accepted if it carries an `X-Member-Email` header matching an active member.
  - `POST /login/request` is refused with 403 "Login links are switched off."
- Roles are member and organiser.
  - An ordinary member calling an organiser-only path gets 403 "Only organisers can do that."
  - An ordinary member sees only their own details.
  - Organisers can sign up for trips like members.

## Errors
- Every refused call returns `{"error": "<code>", "message": "<one plain sentence ending with a full stop>"}`.
- Codes are `bad_request` (400), `unauthorized` (401), `forbidden` (403), `not_found` (404) and `conflict` (409).
- A body that is not valid JSON gets 400 "The request body is not valid JSON."

## Members
- `POST /members` (organiser) takes name, email, phone and optional `organiser: true`. Organisers can create organisers.
  - A missing name, email or phone gets 400 "Name, email and phone are all needed."
  - An email without @ gets 400 "That is not an email address."
  - A duplicate address gets 409 "That email is already a member."
  - An address belonging to a removed member gets 409 "That email belongs to a removed member."
  - On success the member gets an email with subject "Welcome to Walking Club" and body "Hello Anna, an organiser has added you to Walking Club. Open this link to log in: https://club.example/login?token=abc123 The link works for 7 days." The link is their first login link.
- `GET /members` (organiser) replies `{"members": [...]}` with every member including removed ones. Each has `id`, `name`, `email`, `phone`, `organiser` and `active` (true or false).
- Removal switches the member off (`active: false`) and deletes nothing. The member cannot log in.
  - Their places on future trips are freed and passed on by the normal waiting-list rules.
  - Past trips still show them.
  - They get no email.
  - Removing an already removed member returns 200 and changes nothing.
  - Removing the last remaining organiser is refused with 409 "The club must keep at least one organiser." Demoting an organiser is not offered.
- `POST /members/{id}/anonymise` (organiser) replies 200 `{"ok": true}`. The name becomes "Former member", the email and phone are removed, and past trips still count them as going.

## Trips
- An organiser creates a trip with title, `starts_at` (UTC, e.g. 2027-05-01T08:00:00Z), `places`, `meeting_point` and optional `contacts`. Validation errors, all 400:
  - "The title must be 1 to 120 characters."
  - "Places must be a whole number from 1 to 500."
  - "The trip must start in the future."
  - "A meeting point is needed." (`meeting_point` is 1 to 200 characters)
- `contacts` is a list of organiser member ids. It starts as the id of the organiser who made the trip.
  - It can be set at creation and by PATCH.
  - A non-organiser id gets 400 "Every contact must be an organiser."
  - An empty list is accepted.
- `PATCH /trips/{id}` can change title, `starts_at`, places, `meeting_point` and `contacts`.
  - On a cancelled trip it returns 409 "This trip is cancelled."
  - On a started trip it returns 409 "This trip has already started."
- Every trip reply keeps `starts_at` in UTC as sent. It adds `starts_at_local` (e.g. "2027-05-01 09:00"), `timezone` (e.g. "Europe/London"), `meeting_point`, `contacts`, `cancelled`, `reason`, `places`, `places_taken` and `me`.
- `me` is `{"status": "going"|"waiting"|"offered"|"none", "position": number|null, "guest_name": text|null, "offer_expires_at": time|null}`.
- `GET /trips` returns `{"trips": [...]}`: every trip that has not started, cancelled ones included (`"cancelled": true`), soonest first.
  - `?from=2027-05-01&to=2027-05-31` lists trips starting on those dates in the club's zone, both days included, and may include trips that have started.
  - A badly formed date gets 400 "Dates must look like 2027-05-31."
- `GET /trips/{id}` returns the trip. An unknown id gets 404 "There is no such trip."
- A member with a place sees `going` as a list of `{"name": "Mary O."}` (first name plus first letter of last name; a one-word name is shown as that word). `waiting` is not sent. Everyone's name is shown.
- A member without a place gets no `going` or `waiting` lists, only the `places` and `places_taken` counts.
- Organisers see `going` and `waiting`, each entry `{"member_id", "name", "phone", "guest_name"}` (`guest_name` null when none). Phone numbers and full names are for organisers only.
- Changing title, start or meeting point emails everyone going or waiting with subject "Changed: Helvellyn ridge", listing the new title, "Time: Saturday 1 May at 09:00" and "Meet at: Grasmere car park". If nothing members can see changed (places alone, or an unchanged title), no email is sent.
- Cancelling uses `POST /trips/{id}/cancel` with an optional `reason` of up to 500 characters; longer gets 400 "The reason can be at most 500 characters."
  - Everyone going or waiting gets "Cancelled: Helvellyn ridge", with the line "Reason: Storm warning" only if a reason was given.
  - The trip's reminder is never sent.
  - Cancelling an already cancelled trip returns 200 and sends no mail.
  - The trip stays in lists and in `GET /trips/{id}` with `"cancelled": true`.
- Raising places moves waiting people up by the normal rules, with mail. Inside the late window, waiting people are all sent the offer instead.
- Lowering places always goes through and removes nobody.
  - The trip is over-full and takes no new places. A new sign-up joins the waiting list.
  - A drop-out moves nobody up until going is below the new number.

## Sign-up, drop-out and the waiting list
- `POST /trips/{id}/signup`: with a free place the reply is 200 `{"status": "going"}`; when full it is `{"status": "waiting", "position": 3}`.
  - Emails: "You are going on Helvellyn ridge", or one saying they are 3rd on the waiting list.
  - Signing up again when already on the trip returns 200 with the same state (including waiting and position) and duplicates nothing.
  - A cancelled trip is refused with 409 "This trip is cancelled."
  - A started trip is refused with 409 "This trip has already started."
- `POST /trips/{id}/dropout` replies 200 with the member's state after the call, in the signup shape, with `"status": "none"` if they are not on the trip.
  - A drop-out on a cancelled trip returns 200 with the current state.
  - A drop-out on a started trip is refused with 409 "This trip has already started." and the member still shows as going.
  - A drop-out removes the member's guest too.
- A waiting member who drops out and signs up again goes to the back. A member who dropped out and signs up again while a place is free goes straight to going.
- Outside the last `late_window_hours` (24) before the start, a freed place moves the first waiting person to going in strict order, with no time limit and email "You now have a place on Helvellyn ridge" (kind `promoted`).
- When a waiting member's position improves but they have no place, they get an email with subject "You have moved up the waiting list for Helvellyn ridge". Body: "You are now 2nd on the waiting list for Helvellyn ridge on Saturday 1 May at 09:00. To drop out, open the trip in the club app and choose Drop out." The time is in the club's zone.
- Inside the last 24 hours before the start, nobody is moved automatically.
  - If a place is free and nobody is waiting, a sign-up takes it at once (`{"status": "going"}`), and a freed place with nobody waiting stays free with no email.
  - If people are waiting, a free place is offered to everyone waiting at once, by email with subject "A place has come up on Helvellyn ridge". Body includes: "The first member to accept gets it. The offer stays open until the trip starts at 09:00 on 1 May." The time is in the club's zone.
  - The offer has no deadline and does not lapse before the start. Waiting members show `me.status` "offered" with `offer_expires_at` equal to the trip's `starts_at`.
  - While an offer is open, a new sign-up joins the waiting list behind the others and gets the offer too. Calling signup again only returns the same status.
  - `POST /trips/{id}/accept`: the first to call gets the place and a 200 `{"status": "going"}`. Everyone still waiting keeps their order.
  - A repeat accept by the winner still succeeds. Anyone else gets 409 "Sorry, that place has already gone."
  - When the place is taken, every other member who was offered it gets the email "The place on Helvellyn ridge has gone". It says they are still on the waiting list and gives their position.
  - A member declines by dropping out, which removes them from the waiting list.
- Empty-place alert: if a place is still empty `empty_place_alert_hours` (6) before the start, the trip's contacts get one email "Empty place on Helvellyn ridge" saying how many places are free and how many members are waiting. It is sent whether or not anyone is waiting, once per trip, and moving the start does not send it again.

## Guests
- A member brings one named guest by sending `guest_name` with the signup. The booking counts 2 in `places_taken`. The limit is `guest_limit` (1); asking for more gets 400 "You can bring at most 1 guest."
- A guest never waits alone. Member and guest are one booking needing two places, and the whole booking waits if two places are not free. A single person behind them may take the one remaining place.
- `guest_name` appears on the member's own entry in `going` or `waiting` and in `me`. A guest is not a separate entry.
- Adding a guest later is a second sign-up with `guest_name`. If there is no free place, it is refused with a plain message and the booking stays as it was.
- A member takes only the guest off with `{"guest": true}` in the drop-out body. The member keeps their place and the guest's place is passed on like any other free place.

## Acting for another member
- An organiser can sign up or drop out a member by sending `member_id` in the body.
  - An ordinary member sending someone else's `member_id` gets 403 "Only organisers can act for another member."
  - An unknown id gets 404 "There is no such member."
  - A removed member gets 409 "That member has been removed."
- The member is emailed (kind `on_behalf`), for example "An organiser has signed you up for Helvellyn ridge". The email says which organiser did it.

## Reminders
- One reminder per trip, `reminder_days` (2) before the start at `reminder_hour` (09:00) club time, both from config.
- It goes only to people with a place, not to those waiting. A member with a guest gets one reminder.
- Subject "Reminder: Helvellyn ridge on Saturday 1 May at 09:00". Body "Meet at Grasmere car park at 09:00. To drop out, open the trip in the club app and choose Drop out." Times are in the club's zone, 24-hour HH:MM.
- A member who gets a place after the reminder time is sent the reminder once, straight after.
- Moving a trip's start does not send a second reminder if one has been sent, because the change email gives the new time. The reminder is otherwise computed from the new start.
- Each reminder and the empty-place alert is sent exactly once across restarts and clock jumps. A background thread checks every 0.5 seconds against the current time (now.txt if present). The "done" mark is stored in the database in the same commit that queues the mail.

## Mail
- All mail is plain text. Each message is one JSON file in `DATA_DIR/outbox/`, named `<UTC time>-<counter>.json`, with `to`, `subject`, `body`, `kind` and `reply_to` (a list of addresses).
- Kinds: `login`, `welcome`, `signup`, `waiting`, `moved_up`, `promoted`, `offer`, `gone`, `changed`, `cancelled`, `empty_place`, `on_behalf`, `reminder`.
- `reply_to` lists the email addresses of the trip's `contacts`. Only when none are left does it use `club_contact`. It is never a no-reply address.
- Emails never contain another member's details.
- If `MAIL_SENDER` names an importable Python module, mail goes through its `send(message)` (message is a dict, it raises on failure). Otherwise it is written to the outbox.
- If sending fails, the action still succeeds. The failed mail is kept and not retried, with no throttling when many are sent.
- `GET /mail/failures` (organiser) replies `{"failures": [{"to", "subject", "kind", "at"}]}` with no body or login link.
- Wording lives in a `templates/` folder beside `server.py`, read once at start, one file per kind named `<kind>.txt`: a first line `Subject: ...`, a blank line, then the body.
  - Placeholders are {name}, {title}, {when}, {meeting_point}, {reason}, {position}, {link} and {club_name}. An unknown placeholder stops the server at start with a clear message.
  - Organiser-written text (such as a cancellation reason) has line breaks stripped and is escaped when substituted.

## Action log
- `GET /log` (organiser) replies `{"log": [...]}`. Each entry is `{"at", "by", "action", "member", "trip_id"}`, where `by` and `member` are email addresses.
- It records everything an organiser does for someone else or to a trip: sign-ups and drop-outs on behalf (actions `signup`, `dropout`), trip changes, cancellations and contact changes. The member field is null where no member is involved.

## Documentation and tests
- A `README.md` beside `server.py` gives a non-developer volunteer copy-and-paste steps for starting, restarting, backing up (copy `DATA_DIR` while the server is stopped), upgrading and editing `config.json`.
- Tests are Python `unittest` files under `tests/`, run with `python3 -m unittest`. Each starts the server on a temporary `DATA_DIR` and moves the clock through `now.txt`. They cover login/logout, sign-up, guests, waiting-list moves, late offers and accept, place changes, cancellation, reminders, the empty-place alert, export/import and a kill and restart in the middle.

# Parked for later
- Organisers see when each member last logged in.
- Read-only committee role (sees every trip and who is going, changes nothing, 403 "The committee can only view").
- Membership expiry date, with new sign-ups refused after it.
- Members choose whether their name is shown to others going (hidden names appear as "Another member").
- Late offers also sent as a text message to the member's phone (`DATA_DIR/sms/`).
- Organisers mark who turned up, and each member has a count of missed trips.
- Calendar file attached to trip emails.
- Tracking whether each email was delivered and opened, shown to organisers per member.
- Per-member reminder setting (days ahead, or reminders off).
- Per-member "do not offer me a place less than N days before a trip".
- Adding many members at once from a CSV file.
- Trips that repeat on a schedule or are copied from an earlier trip.
- Filtering `GET /log` by member and date, and keeping the log for two years.
- Difficulty grade on trips and filtering the trip list by grade.
- Organiser CSV download of who is going on one trip, for printing.
- A guest's own email address, so the guest gets the reminder too.