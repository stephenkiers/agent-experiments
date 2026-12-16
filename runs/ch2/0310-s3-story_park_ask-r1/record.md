# This ticket

## Platform and running
- Python 3, standard library only. `python3 server.py` starts it.
- One process handles one request at a time. It binds only to 127.0.0.1 on the port in `PORT`. A proxy in front provides TLS and the https://club.example name.
- It serves one club only. A second club runs its own server with its own `DATA_DIR` and `config.json`.
- Requests and replies are JSON over HTTP. The endpoints the tests call are in `CONTRACT.md`. Endpoints and fields not listed in this record follow `CONTRACT.md`.
- Environment variables: `PORT`, `DATA_DIR`, `ORGANISER_EMAIL`, `MAIL_SENDER`, `IMPORT_FILE`, `AUTH`.
  - The fallback for a trip's reply-to address is `club_contact` in `config.json`, never an environment variable.
- If `DATA_DIR/now.txt` exists, its ISO 8601 UTC time is the current time. It is read afresh each time the time is needed.
- All times in replies and files are UTC, like `2027-05-01T08:00:00Z`.
- All times in mail, and the `from` and `to` filters, use the club timezone via `zoneinfo`.
- Every date and time in an email is written in club time as "Saturday 1 May 2027 at 09:30".
- A README beside `server.py` gives the secretary the steps to start the server, to take a backup with `GET /export`, and to restore with `IMPORT_FILE`.
- There are no API keys and no webhooks. Another system connects only by logging in as a member or organiser.
- Every request body that is not valid JSON gets 400 "The request body is not valid JSON."

## Config (`DATA_DIR/config.json`)
- It is read once at startup. Any key left out takes its default.
- Keys and defaults:
  - `club_name` "Hillside Walking Club"
  - `club_contact` "secretary@hillsidewalkers.example"
  - `timezone` "Europe/London" (so 09:00 follows daylight saving)
  - `login_link_days` 7
  - `session_days` 90
  - `login_requests_per_hour` 3
  - `reminder_days` 2
  - `reminder_hour` 9
  - `late_window_hours` 24
  - `guest_limit` 1
  - `empty_place_alert_hours` 6
  - `claim_hours` 24
- The day and hour settings must be whole numbers. `reminder_hour` is 0 to 23. `timezone` must be a real zone name.
- `claim_hours` is stored and checked as a whole number of 1 or more, and is 24 unless changed. It is a working setting, not a dead one.
- A malformed file or any invalid value stops the server with one plain line and a non-zero exit.
- No credentials are ever written to `config.json` or the export.

## Storage
- All data is JSON files in `DATA_DIR`:
  - `members.json`
  - `trips.json`
  - `signups.json`
  - `sessions.json`
  - `login_tokens.json`
  - `login_requests.json`
  - `reminders_sent.json`
  - `mail_log.json`
  - `mail_queue.json`
  - `organiser_log.json`
- Each file holds `"version": 1`. Each is written to a temporary file and renamed, so a crash never leaves half a file. Everything is still there after a restart.
- A newer server reads a version 1 file and upgrades it. It refuses to read a file whose version is higher than it knows, printing one plain line and exiting non-zero.
- Sessions and login tokens are 32 random bytes in URL-safe text from `secrets`. A switched-off member's tokens and sessions are kept but refused.
- The server appends one line per email, sign-up, drop-out and error to `DATA_DIR/server.log`.
- Trips, sign-ups, emails, the log and the organiser log are kept indefinitely, except the personal details of removed members, which stay in the records switched off (see Members).
- A sign-up record holds `member_id`, `trip_id`, `status`, `guest_name`, a sequence number that fixes the waiting order, and the time it was made.

## Login and sessions
- A member types their email address and receives an email with the subject "Your club login link", kind `login`, containing a link like `https://club.example/login?token=k3j9x2`.
- Addresses are compared ignoring capital letters and spaces, so "  Ann@Club.org " finds `ann@club.org`.
- `POST /login/request` always replies 200 `{"ok": true}`, whether or not the address belongs to a member and whether or not the limit has been reached.
- The limit is 3 link requests per address per hour (`login_requests_per_hour`), counting addresses that are not members.
  - The fourth request sends no mail and still gets the same 200.
  - An unknown address gets the same 200 and no email.
- A request with no valid email address, such as "ann@", gets 400 "Please enter a valid email address." and is not counted against the limit.
- A login link works for 7 days (`login_link_days`) and can be used more than once.
- `POST /login` replies 200 `{"session", "member_id", "organiser"}`. The session lasts 90 days (`session_days`).
- A link that does not exist gets 401 "This login link is not valid."
- A link older than 7 days gets 401 "This login link has expired, please ask for a new one."
- A link sent earlier to a member who has since been switched off gets the same 401 "This login link is not valid."
- `POST /logout` can be called by anyone logged in. It ends that session at once and replies 200 `{"ok": true}`. The member's sessions on other devices keep working.
- A call with no session, a wrong session or an ended session gets 401 "Please log in again."
- `GET /me` can be called by anyone logged in and returns `{"id", "name", "email", "phone", "organiser"}`.
- With `AUTH=header`, the caller is the member named in the `X-Member-Email` header and no login links are sent. `POST /login/request` is refused with a 400 and a plain sentence.
- A member who tries something only organisers may do, such as creating a trip, gets 403 "Only organisers can do this."

## Members and organisers
- There are two roles, member and organiser. Every organiser can do everything. An organiser can also sign up for trips as a member.
- An organiser adds a member, optionally with `"organiser": true` to create another organiser.
  - A new member gets a welcome email, kind `welcome`, with subject "Welcome to {club_name}" and their first login link. It says in one line how to sign up for a trip after following the link.
  - Under `AUTH=header` the welcome email contains no login link.
  - An email matching an existing one, ignoring capitals and spaces, gets 409 "A member with this email already exists."
  - An email that belongs to a removed member is also refused with 409 and a plain sentence such as "This email belongs to a removed member."
- `GET /members` is organiser-only and replies `{"members": [...]}`, each member as `{"id", "name", "email", "phone", "organiser", "removed"}`.
- An organiser removes a member. The member is switched off, not erased:
  - They cannot log in, and their sessions and login tokens are refused at once.
  - Their places on trips that have not started are freed and passed on as for any drop-out.
  - Their places on trips that have started stay in the lists, so past trip lists still show them.
  - They get no mail.
  - Their name and email stay in the records and in the export.
- An organiser can remove themselves. The reply is 200 and their session ends at once.
- A request that would remove the last organiser is refused with 409 and a plain sentence.

## Trips
- An organiser creates a trip with `title`, `starts_at`, `places` and `meeting_point`.
  - `places` must be a whole number of 1 or more. Otherwise 400 with a plain sentence such as "A trip needs a whole number of places, at least 1."
  - `starts_at` must be in the future. Otherwise 400 saying which value is wrong, such as "A trip must start in the future."
  - A missing `meeting_point` gets 400 "A trip needs a meeting point."
- Extra fields on a trip or member, such as `difficulty`, `cost`, `kit_list` or `payment_status`, are stored and returned unchanged. The tool does nothing with money or reservations.
- A trip's `contacts` is a list of organiser member ids.
  - It starts as the organiser who made the trip.
  - It is changed with `PATCH /trips/{id}` as `{"contacts": [3, 7]}`.
  - An id that is not an organiser gets 400 "Every contact must be an organiser."
- An organiser changing a trip that is cancelled or has started gets 409 "This trip is cancelled." or "This trip has already started."
- Lowering places:
  - Cutting `places` below the number going is allowed and nobody is removed.
  - The trip is then over-full and takes no more sign-ups. New sign-ups join the end of the waiting list.
  - A drop-out moves nobody up until the going count falls below the new `places`.
  - `GET /trips/{id}` shows organisers `"over_full": true`.
- Raising places promotes the waiting people in order, for example 12 to 15 promotes the first 3, and each gets the promoted email.
  - Inside the late window, the new places are offered to everyone waiting, first to accept, instead of being given in order.
- Changing title, start time or meeting point sends every going and waiting person an email with the subject "Ridge Walk has changed" (kind `changed`) listing the new title and time.
  - Changing only places sends no "has changed" email, apart from the promotion emails to anyone promoted.
- Cancelling:
  - `POST /trips/{id}/cancel` takes an optional `{"reason"}` of at most 500 characters. A longer one gets 400 "The reason can be at most 500 characters."
  - Everyone going and waiting gets an email with the subject "Ridge Walk is cancelled" (kind `cancelled`).
  - The body reads "Ridge Walk on Saturday 1 May 2027 at 09:30 is cancelled." followed by "Reason: " and the reason when one was given. This wording lives in the cancellation template.
  - Further sign-ups are refused and no reminders are sent.
  - The trip stays in the list with `"cancelled": true`.
  - Cancelling an already cancelled trip replies 200 and sends no second email.
- Trip list (`GET /trips`):
  - It shows upcoming trips and cancelled trips that have not yet reached their start time, soonest first. Trips that have started are hidden unless `include_past=true`. With `include_past=true` the list is still soonest first.
  - It can be narrowed with `from=2027-05-01`, `to=2027-05-31` and `include_past=true`. `from` and `to` are whole days in club time, so `to=2027-05-31` includes a trip starting at 23:00 on the 31st.
  - A `from` or `to` that is not a date gets 400 with a plain sentence such as "Dates must look like 2027-05-31."
  - Each trip carries the asking member's own status in `me`.
- A trip returned to a member has `id`, `title`, `starts_at`, `places`, `places_taken`, `meeting_point`, `cancelled`, and `me`.
  - `me` is `{"status": "going" | "waiting" | "offered" | "none"}`, with `position` when waiting. "none" is used rather than null.
  - A member with a place also gets `going`, a list of `{"name": "Mary O."}` (first name and initial). Phone numbers and full names stay with organisers.
  - A member without a place sees only the count in `places_taken`.
  - A guest appears to other going members as `{"name": "Tom B. (guest of Mary O.)"}`.
- A trip returned to an organiser also has `contacts`, `cancel_reason`, `over_full`, and the full going and waiting lists. Each entry is `{"member_id", "name", "phone", "guest_name"}`, with `guest_name` null when there is no guest.
- A trip that does not exist gets 404 "That trip could not be found."

## Sign-up, drop-out and waiting list
- `POST /trips/{id}/signup`:
  - With a free place, the member gets status "going" and an email with the subject "You're going on Ridge Walk" (kind `confirmed`).
  - With a full trip, an over-full trip, or a trip that already has people waiting, the member joins the end of the waiting list and is never put ahead of anyone. They get status "waiting" with their position and an email with the subject "You're on the waiting list for Ridge Walk (position 3)" (kind `waiting`).
  - A member who dropped out and signs up again is a fresh sign-up at the end of the list.
  - Signing up for a trip already joined replies 200 with the current status and sends no email.
- `POST /trips/{id}/dropout` replies 200 `{"status": "none"}`.
  - The subject is "You've dropped out of Ridge Walk" (kind `dropped`). A waiting member who leaves the list gets "You're off the waiting list for Ridge Walk".
  - Dropping out of a trip not joined replies 200 with the current status and sends no email.
  - A drop-out also takes the member's guest off, and the email says so.
- Sign-up or drop-out on a trip that has started gets 409 "This trip has already started." On a cancelled trip it gets 409 "This trip is cancelled." A drop-out after the start is refused and the member still shows as going.
- There is no cutoff before the start. A member can sign up or drop out right up to the minute the trip begins.
- Organisers are not emailed about sign-ups or drop-outs.
- When a waiting person moves up one position because someone ahead left, they are not emailed.
- Promotion outside the late window:
  - When a place frees on a trip that starts more than `late_window_hours` (24) away, the first waiting booking is promoted automatically, with no confirmation step.
  - It gets an email with the subject "A place opened up on Ridge Walk: you're going" (kind `promoted`).
  - This email names the trip, gives its date and says how to drop out.
  - A booking is promoted only when all its places are free.
- Late window (the trip starts within `late_window_hours`, 24, or less):
  - When a place opens, nobody is moved. Every waiting member gets an email with the subject "A place opened on Ridge Walk: first to accept gets it" (kind `offer`), and their `me.status` is "offered".
  - The first to call `POST /trips/{id}/accept` becomes going and the reply is 200 `{"status": "going"}`. A repeat accept by the winner also gets 200 `{"status": "going"}`.
  - Everyone else who was offered the place is emailed at once with the subject "The place on Ridge Walk has gone" (kind `gone`) and stays on the waiting list with their old position.
  - An accept that is too late, or from someone not waiting, or when no place is on offer, gets 409 "That place has already gone."
  - The offer stays open until the trip starts.
  - A member not yet on the trip who signs up while a place is open takes it at once as if accepting. The others are told it has gone.
- Empty-place alert:
  - If a place is still empty `empty_place_alert_hours` (6) before the start, the trip's contacts get one email with the subject "Ridge Walk still has 1 empty place" (kind `alert`).
  - It is sent only for a trip that was full at some point.

## Guests
- A member may bring one named guest, up to `guest_limit` (default 1). The member signs up with `{"guest_name": "Tom Baker"}`.
- The guest takes a place. A booking with a guest counts 2 in `places_taken`.
- A guest never waits alone. If only one place is free, the member and guest wait together as one booking.
- A second guest on one trip gets 409 "You can bring 1 guest on a trip."
- `DELETE /trips/{id}/guest` takes the guest off without the member dropping out. It replies 200 `{"status": "going"}` and the freed place is passed on like any other.
- Organisers see the guest's full name, with the member's phone number.

## Acting for a member
- `POST /trips/{id}/signup` and `POST /trips/{id}/dropout` take an optional `member_id` for an organiser acting on a member's behalf. Some members phone.
- The same rules apply as for the member: a full trip puts the member on the waiting list, and a started or cancelled trip is refused with the same 409 messages.
- The member is emailed (kind `onbehalf`) with the subject "Ann Lee has signed you up for Ridge Walk" or "Ann Lee has dropped you from Ridge Walk", naming the organiser.
- A `member_id` that does not exist or is a removed member gets 404 "That member could not be found."
- A member sending a `member_id` other than their own gets 403 "Only organisers can act for another member."

## Reminders
- Each trip sends one reminder `reminder_days` (2) days before the start, at `reminder_hour` (9) club time. It goes only to people going, never to people waiting.
- The subject is "Reminder: Ridge Walk is on Saturday 1 May at 09:30" (kind `reminder`). The body gives the meeting point, the start time and the line "Can't come? Reply to this email or drop out in the app so someone else can have your place."
- Each going person gets at most one reminder per trip.
  - If the reminder is overdue and the trip has not started, it is sent at once. This covers a trip created less than 2 days before the start, a sign-up inside the reminder period, and a clock jump.
  - A trip rescheduled before its reminder was sent gets the reminder at the new time.
  - Cancelled trips send none.
- A background loop reads `now.txt` afresh every half second and sends due reminders. It records each as sent in `reminders_sent.json` before moving on, so none is sent twice and none is missed after a restart.

## Mail
- Each email is one JSON file in `DATA_DIR/outbox/`, named like `000123-promoted.json`, with `to`, `subject`, `body`, `kind`, `reply_to` (a list of addresses), `trip_id` (or null) and `created_at`.
- `kind` is one of `login`, `welcome`, `confirmed`, `waiting`, `promoted`, `dropped`, `offer`, `gone`, `changed`, `cancelled`, `reminder`, `alert`, `onbehalf`.
- Mail is plain text, with no no-reply address, because members reply and a person must get it.
- `reply_to` lists the trip's contacts' email addresses. When no contacts are left it falls back to `club_contact` in `config.json`. Mail not about a trip uses `club_contact`.
- Wording lives in `templates/<kind>.txt` beside `server.py`, one file per kind, so the secretary can change it.
  - The first line is the subject and the rest is the body.
  - Placeholders include `{club_name}`, `{trip_title}`, `{when}` and `{reason}`.
  - All mail is in English.
- Sending is done by the module named in `MAIL_SENDER`, which has `send(message)`.
  - `message` is a dict with `to`, `subject`, `body`, `kind`, `reply_to` and `trip_id`.
  - The default module is the bundled `mail_outbox`, which writes the outbox files.
  - `send` raises on failure, and a send that takes over 10 seconds counts as failed. Real sender modules read their own SMTP credentials from environment variables.
- When an email cannot be sent, the sign-up or change still succeeds. The email is kept in `mail_queue.json` and retried every 10 seconds until it is sent.
- `GET /mail/failures` is organiser-only and replies `{"failures": [{"id", "to", "subject", "kind", "failed_at", "attempts", "error"}]}`.

## Organiser log
- `GET /log` is organiser-only and replies `{"log": [...]}`, newest first.
- Each entry is `{"at", "by", "action", "member", "trip_id"}`, with `by` and `member` as email addresses and `action` such as "signup".

## Export and import
- `GET /export` is organiser-only and replies 200 with one JSON file `{"version": 1, "config", "members", "trips", "signups", "organiser_log", "mail_log", "failed_mail"}`.
  - It includes removed members (switched off, with name and email) and the waiting order.
  - It holds no sessions or login tokens.
- `IMPORT_FILE` is the path of an export file, and a new server starts from it.
  - The server refuses to start with it when `DATA_DIR` already holds data, or when the file's version is higher than 1. It prints one plain line and exits non-zero.

## Refusals
- A refused call returns its 4xx status and `{"error": "trip_not_found", "message": "That trip could not be found."}`.
- `error` is a short snake_case code. `message` is a full plain sentence ending in a full stop, with no field names.
- All refusal wordings above follow this style, for example "That place has already gone." and "That member could not be found."

## Tests
- Python `unittest` files in `tests/` start the real server on a free port with a fresh `DATA_DIR` and move the clock through `now.txt`.
- They cover:
  - login links and the 3-an-hour limit, and logout
  - promotion, and late-window offers
  - cutting places leaving the trip over-full (tested instead of a refusal)
  - reminders at 09:00 club time, 2 days before, including clock jumps and restarts
  - guests
  - cancellation with a reason
  - member removal and switching off
  - last-organiser protection
  - duplicate emails
  - export and import
  - the shape of every refusal
  - `AUTH=header`

# Parked for later

- Organisers see when each member last logged in (`last_login_at` in `GET /members`, recorded at `POST /login`).
- A difficulty grade on trips, with validation (easy, moderate or hard) and filtering the trip list by it.
- Each member chooses whether their name is shown (`PATCH /me` with `show_name`, shown to others as "A member").
- Calendar files (ics) on trip emails, with `METHOD:CANCEL` on cancellations.
- A trip repeating on a schedule (`repeat`), and copying a trip with `POST /trips/{id}/copy`.
- Each member sets how many days ahead their reminder comes, or turns reminders off (`PATCH /me`, `reminder_days` 1 to 14).
- Tracking whether each email was delivered and opened, shown to organisers per member (`GET /members/{id}/mail`).
- A membership expiry date, after which a member cannot sign up.
- Organisers edit a member's details directly (`PATCH /members/{id}`), including demoting an organiser.
- An organiser adds many members at once from a CSV file (`POST /members/import`).
- A guest can have their own email address and receives the reminder too.
- A late offer of a place also sent as a text message to the member's phone.
- Each member can say "do not offer me a place less than N days before a trip" (`offer_cutoff_days`).
- An organiser downloads who is going on one trip as a CSV file for printing (`GET /trips/{id}/going.csv`).
- Restoring a removed member (`POST /members/{id}/restore`).
- A read-only committee role.
- The organiser log kept for two years (`log_keep_days`), and filtered by member and by date.
- An organiser marks who turned up, and each member has a count of trips they did not turn up for.
- Trip leader and treasurer roles, and translated mail templates for a member language preference (raised by the developer as later versions; this version has only member and organiser and English mail).