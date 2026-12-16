# This ticket

## Runtime, configuration and settings
- Python 3, standard library only. `python3 server.py` starts it. The endpoints the tests call are in `CONTRACT.md`.
- The server listens only on 127.0.0.1 on the port in `PORT`. HTTPS and the public host are left to a proxy in front.
- All data lives under `DATA_DIR`.
- If `DATA_DIR/now.txt` exists, its ISO 8601 UTC time is the current time. If it exists but cannot be read or understood, the real clock is used for that moment.
- Environment settings:
  - `ORGANISER_EMAIL` is required. Without it the server refuses to start and prints a plain line saying so.
  - `MAIL_SENDER` is the import name of a module with `send(message)`. The default is `outbox_sender`, a module in the repository root that writes the outbox files.
  - `PUBLIC_URL` defaults to `https://club.example`.
  - `ALLOWED_ORIGINS` is a comma-separated list. With none set, no cross-origin access is given.
  - `IMPORT_FILE` is described under export and import.
- Optional `DATA_DIR/config.json` keys, all checked at start. If a value is invalid, the server refuses to start with a plain line naming it.

| Key | Default / meaning |
|---|---|
| `timezone` | IANA zone, default `Europe/London`, follows daylight saving. This is "club time". |
| `reminder_days` | 2 |
| `reminder_hour` | 9 |
| `empty_place_alert_hours` | 6 |
| `late_window_hours` | 24 |
| `guest_limit` | 1 (guests per trip) |
| `claim_hours` | 24. Read and validated only; no behaviour is defined for it. |
| `club_name` | Used in templates. |
| `club_contact` | An address. Fallback for reply-to and the empty-place alert. |

- The secretary edits `config.json` and the templates. The volunteer who runs the server restarts it. The volunteer also copies `DATA_DIR` every night and restores it when needed.
- At start, if no member has the `ORGANISER_EMAIL` address, one is created, named "Organiser", with no phone, as an organiser. If the member exists, they are made an organiser. This is the recovery route if every organiser is lost.
- The first organiser logs in only if switched on.
- One club per server, about 200 members, one server process. Another club gets a separate installation.
- Nothing is logged beyond the data itself. No server action log.
- Trips, members and emails are kept indefinitely. Nothing is erased or anonymised, and the outbox is never cleaned up. Requests for personal data are handled by an organiser by hand.
- Unknown extra fields in request bodies are ignored, never stored or returned.

## Storage, durability, concurrency, security
- All trips, sign-ups, waiting lists, sessions, login tokens and reminder state survive a restart or kill.
- A confirmed sign-up survives the server being killed. Data files are written so a crash never leaves a half file.
- Under any load, exactly one of several simultaneous requests for the last place gets it. No confirmed sign-up is ever lost.
- Login and session tokens are stored hashed. Files and folders under `DATA_DIR` are readable only by the server's own user (0600/0700).
- Request bodies over 64 KB are refused with 413.
- Line breaks are stripped from anything placed in an email subject or header.
- There is no rate limit by source address.
- CORS: when the request `Origin` is in `ALLOWED_ORIGINS`, reply with `Access-Control-Allow-Origin` set to that origin and allow the `Authorization` and `Content-Type` headers. Answer `OPTIONS` with 204. Otherwise send no CORS headers.

## Errors
- A refused call returns a 4xx status and the body `{"message": "<full plain sentence>"}`, with no other fields.
- No message names a field or code (no `guest_name`, `starts_at` and so on). The same wording is used whenever the same thing goes wrong.
- Statuses:
  - 400: bad or malformed input, invalid JSON, wrong kind of field, a bad date, an empty or malformed email or name.
  - 401: missing, unknown, expired or logged-out session, with a message asking the person to log in again.
  - 403: not allowed.
  - 404: trip or member does not exist.
  - 409: conflict with the current state.
  - 413: body too large.
- A member doing an organiser-only action gets 403 "Only organisers can do this."
- Fixed wording, all 409 unless stated:
  - Duplicate `POST /members`: "A member with that email address already exists."
  - Removing or demoting the last active organiser: "The club must keep at least one organiser."
  - Dropping out after the start: "This trip has already started, so you cannot drop out."
  - Signing up for a cancelled trip: "This trip has been cancelled, so you cannot sign up."
  - Adding a guest to a full trip: "The trip is full, so a guest cannot be added."
  - A late accept: "Sorry, that place has already been taken."
  - An accept from someone with nothing on offer: "There is no place on offer for you on this trip."
  - A member sending `member_id` (403): "Only organisers can sign other people up."
- Bad or expired login token on `POST /login` (401): "This link has expired or is not valid. Please ask for a new one."
- Signing up after the start is refused with a plain message that the trip has started (409).

## Login, sessions, logout
- `POST /login/request` takes an email. A missing or malformed address is refused with 400 and a plain message.
- Any well-formed address, member or not, switched-off or not, over the limit or not, gets 200 `{"message": "If that address belongs to a member, a login link has been sent."}`. Same status and body every time.
- Mail is sent only for an active member within the limit. Nobody unknown is created.
- Limit: 3 requests per address per hour, counting the previous 60 minutes. Addresses are compared ignoring case and spaces. Non-member addresses count too. The fourth request gets the normal reply and no mail.
- The login email (kind `login`) contains `<PUBLIC_URL>/login?token=<token>`.
- A link is valid for 7 days and can be used more than once. Requesting a new link does not cancel earlier ones. Lifetimes are fixed, not settings.
- `POST /login` with the token starts a session lasting 90 days. A bad, unknown or over-7-day token, or one belonging to a switched-off member, is refused with 401 and the wording above.
- A session is sent as `Authorization: Bearer <session>`.
- `POST /logout`: any logged-in person, body `{}`, ends the calling session at once, replies 200 `{}`.

## Members
- Member fields returned to organisers: `id`, `email` (lower-cased and trimmed), `name`, `phone`, `organiser`, `active` (false when switched off).
- Emails are unique, compared ignoring case and spaces. Name is limited to 100 characters.
- `POST /members` is organiser-only. Body: `email`, `name`, `phone`, `organiser`. Reply 201 `{"id": ...}`.
  - An empty name or email, or an email that is not an address, is refused with 400.
  - A duplicate address, including a switched-off member's, is refused with 409.
  - The new member is emailed a `welcome` mail carrying their first login link.
- `GET /members` (organiser-only) replies 200 `{"members": [...]}`.
- `GET /members/{id}` (organiser-only) replies the member.
- `PATCH /members/{id}` (organiser-only) accepts `email`, `name`, `phone`, `organiser`, and replies 200 with the member.
- `GET /me` (any logged-in person) replies 200 with `id`, `email`, `name`, `phone`, `organiser`. Members see their own details; only organisers change them.
- Organisers can add, demote and remove organisers, themselves included, while another active organiser remains. A demoted organiser loses rights at once.
- Removing or demoting the last active organiser is refused (409) with the fixed wording above.
- An organiser can sign up for trips like any member. Any organiser can do anything on any trip.
- `DELETE /members/{id}` switches the member off. It does not delete them. It replies 200 `{}`.
  - Their sessions and login links stop at once and they cannot log in.
  - Their places on future trips, waiting ones included, are freed and passed on by the normal rules.
  - Past trip lists still show them. They get no email.
  - Switching off someone already off is a harmless 200.
- `POST /members/{id}/activate` (organiser-only) switches a member back on and replies 200 `{}`.

## Trips
- Trip fields: `id`, `title` (≤200 characters), `starts_at`, `places`, `places_taken`, `meeting_point` (required, ≤200 characters, editable), `cancelled` (true/false), `me`. Organisers also get `contacts`.
- `starts_at` is returned in club time with its offset, not UTC. Every time shown anywhere is club time.
- A submitted start time must carry a time zone or `Z`, otherwise it is refused. It must be in the future, and exactly now counts as past.
- `places` is a whole number of at least 1, with no maximum.
- `contacts` is a list of member ids, changeable by organisers, returned only to organisers. If left out on create, it is the organiser who made the trip.
- `POST /trips` (organiser-only) takes `title`, `starts_at`, `places`, `meeting_point` (all required), and optional `contacts`. It replies 201 `{"id": <id>, "ids": [<id>]}`. `ids` is always present.
- `PATCH /trips/{id}` (organiser-only) accepts `title`, `starts_at`, `places`, `meeting_point`, `contacts`. It replies 200 with the whole trip as the organiser sees it.
  - A past start time or fewer than 1 place is refused, as at creation.
  - Editing a cancelled trip or a trip that has started is refused.
- `POST /trips/{id}/cancel` (organiser-only) takes `{}` or `{"reason": "..."}` (≤500 characters, optional). It replies 200 `{}`.
  - Everyone going or waiting is emailed (`cancelled`, with the reason). The mail carries no calendar entry.
  - The trip stays in the list with `cancelled: true` and takes no more sign-ups.
  - Cancelling an already cancelled trip is a harmless 200 and sends no second email.
- `GET /trips`: soonest first, no pagination. Cancelled trips stay in the list marked `cancelled: true`. Past trips are left out unless `include_past=true`.
  - `from` and `to` (YYYY-MM-DD) are whole days in club time, both ends included. A bad date is refused with 400.
  - Each entry has the base fields and `me`, but no `going` or `waiting`.
- `GET /trips/{id}`, by viewer:
  - A member with a place gets `going` as `[{"name": "Mary O."}]` (the others going, no ids) and `places_taken`. A name is shown as the first word plus the initial of the last word, and a one-word name is shown whole. They never see the waiting list or its length.
  - A member without a place gets `places_taken` only, with no `going` or `waiting` key.
  - Organisers get `going` entries `{"member_id", "name", "phone"}`, with `guest_name` when that member has a guest, and `waiting` entries `{"member_id", "name", "phone"}`.
  - An organiser who is going has the same `me` as anyone and also sees the full lists.
- `places_taken` counts every person with a place, guests included. It can exceed `places`.
- `me` is `{"status": "going"|"waiting"|"offered"|"none"}`, plus `position` when waiting and `guest_name` when they have a guest. A member who dropped out or was never on the trip shows `none`. Waiting positions count from 1 and update as people ahead leave.

## Sign-up, drop-out, waiting list
- `POST /trips/{id}/signup` takes `{}` for yourself. It may also carry `guest_name` (≤100 characters).
  - The reply is 200 `{"status": "going"}` or `{"status": "waiting", "position": N}`.
  - Repeating a sign-up is an idempotent 200 returning the current state (including waiting and position). No second place is taken.
  - A place is taken if one is free, otherwise the member goes to the back of the waiting list. A member who dropped out can sign up again and goes to the back if waiting.
  - Sign-up after the start, or for a cancelled trip, is refused (409).
  - There is no cutoff before the start.
- Strictly first come, first served. No priority members, per-member limits or cap on the waiting list.
- Guests:
  - One guest per trip (`guest_limit`), named in `guest_name`, in the same booking as the member. A booking with a guest counts 2 in `places_taken`.
  - A member may send `guest_name` for their own guest. A member sending `member_id` is refused (403).
  - A guest never waits alone. If fewer than 2 places are free, the member and guest wait together as one entry.
  - When one place is free and a pair is first in line, the first single waiting behind them takes it and the pair keeps its position.
  - If a member is already going, adding a guest is a second signup call with `guest_name`. It replies `{"status": "going"}` if a place is free, otherwise 409 with the fixed wording.
  - A member removes their guest with the drop-out call and `{"guest_only": true}`. Their own place stays, the freed place is passed on, and the reply is 200 `{"status": "going"}`.
  - Only the member is emailed. Organisers see `guest_name` on the member's entry in `going`. Other members do not see the guest.
- `POST /trips/{id}/dropout` takes `{}`, `{"guest_only": true}` or, for organisers, `{"member_id": ...}`. It replies 200 `{"status": "none"}`, or `{"status": "going"}` after `guest_only`.
  - Dropping out when not signed up is an idempotent 200 `none`.
  - Dropping out of a cancelled trip is a harmless 200 that changes nothing.
  - Dropping out after the start is refused (409), and the member stays listed as going.
- Organiser acting for a member: `member_id` in the sign-up or drop-out body, with `guest_name` allowed on sign-up.
  - The member is emailed (`placed_by_organiser` or `removed_by_organiser`), and the email says which organiser did it.
  - Without `member_id`, the organiser acts for themselves.
  - An unknown member is refused with 404. A switched-off member is refused with a plain message.
- Normal promotion (outside the last 24 hours): when a place frees on a trip with people waiting, the first eligible waiting entry gets the place automatically and is emailed (`moved_up`). No confirming and no organiser approval.
  - A switched-off member is skipped.
  - The `moved_up` email names the trip, gives its date and says how to drop out.
  - There is no email when a waiting position changes. The member sees it on the trip.
- Raising a trip's places promotes waiting people by the normal rules, in order, each emailed `moved_up`.
- Lowering `places` below the number going removes and moves nobody, and sends no change email.
  - The trip stays over-full and takes no more sign-ups. Newcomers wait, with positions from 1.
  - A drop-out moves nobody up until the number going is below `places`.
- Sign-up and waiting-list joins email the member (`signup`, or `waiting` with their position).
- Organisers are not emailed about sign-ups or drop-outs.

## Last 24 hours: offers
- Applies when the start is within `late_window_hours` (24).
- When a place opens and people are waiting, nobody is given it automatically. Everyone eligible waiting is emailed an `offer`.
  - The offer stays open until the trip starts.
  - `me` shows `offered` for those waiting while a place is on offer.
  - Switched-off members are skipped.
- When the clock reaches 24 hours before the start and places are already free with people waiting, everyone eligible is emailed the offer at that moment.
- A new sign-up in this window joins the back of the waiting list and is sent the offer too. After that it can accept like anyone else waiting.
- Accepting is `POST /trips/{id}/accept` with `{}`, for members and for organisers acting for themselves. It replies 200 `{"status": "going"}`. The first to accept gets the place.
  - A waiting pair needs 2 free places to accept.
  - The winner repeating the accept succeeds, and so does anyone already going (200 `going`).
  - A later accepter gets 409 "Sorry, that place has already been taken."
  - Someone not offered a place (not waiting, trip not in its last 24 hours, or no free place) gets 409 "There is no place on offer for you on this trip."
  - Everyone else who was offered is emailed (`offer_taken`) once the place is taken.
- If an organiser moves the start so the trip is no longer inside 24 hours, open offers end. Any free place goes to the first waiting person by the normal rules.
- Empty-place alert: if a place is still empty `empty_place_alert_hours` (6) before the start, the trip's `contacts` are emailed (`empty_place`), once per trip. It is not sent again if the place is later filled and freed. If the trip has no contacts left, it goes to `club_contact`.

## Change emails
- When `title`, `starts_at` or `meeting_point` changes, everyone going or waiting gets one `changed` email listing all that changed in the edit. A change to `places` alone sends none.
- Reminders follow a new start time.

## Reminders
- There is one reminder per trip, with the same rule for every trip.
- It is sent `reminder_days` (2) days before the trip's day in club time, at `reminder_hour` (09:00) club time.
- It goes only to members with a place, never to those waiting. It states the meeting point and start time and says how to drop out.
- Each reminder is sent exactly once per person per trip, never twice and never missed, across restarts and clock jumps.
- If the reminder time has already passed (trip created or rescheduled inside the window, clock jump, restart), it goes at once, once.
- A person who gets a place after the reminder time (by signing up, being moved up or accepting an offer) gets it straight away, once.
- If a trip is rescheduled after the reminder went, nobody is reminded again.
- Started or cancelled trips get no reminder.

## Mail
- Each outgoing mail is passed to the `MAIL_SENDER` module's `send(message)`. The default writes one JSON file per mail to `DATA_DIR/outbox/`.
- Each file has `to`, `subject`, `body`, `kind`, `sent_at` (ISO 8601 UTC, e.g. `2027-05-01T08:00:00Z`) and `reply_to`, a list of addresses. For trip mail, `reply_to` is the trip's contacts, or `club_contact` if none are left. For other mail it is `club_contact`.
- Kinds: `login`, `welcome`, `reminder`, `signup`, `waiting`, `moved_up`, `offer`, `offer_taken`, `cancelled`, `changed`, `placed_by_organiser`, `removed_by_organiser`, `empty_place`.
- Templates: one file per kind at `templates/<kind>.txt`, beside `server.py` and not under `DATA_DIR`. They are read at start.
  - A missing file stops the server with a plain line naming the file.
  - The first line is `Subject: <text>`, then a blank line, then the body.
  - Blanks are `{name}`, `{trip_title}`, `{start}`, `{meeting_point}`, `{position}`, `{reason}`, `{changes}`, `{organiser}`, `{login_link}`, `{club_name}`, `{public_url}`.
  - Times in `{start}` are in club time.
- If mail cannot be sent, the action that caused it still goes through. The failed mail is kept with its error in `DATA_DIR/failures/`. There is no automatic retry.
- `GET /mail/failures` (organiser-only) replies 200 `{"failures": [{"to", "kind", "subject", "body", "error", "failed_at"}]}`. For kinds `login` and `welcome`, `body` is left out.

## Organiser log
- `GET /log` (organiser-only) lists everything an organiser does for a member, with who, what and when. It is kept indefinitely for now.

## Export and import
- `GET /export` (organiser-only) replies 200 `{"version": 1, "members": [...], "trips": [...], "mail": [...], "failures": [...], "log": [...]}`.
  - It has no sessions or login tokens, and login-link mail bodies are left out. Everything else comes out whole.
- `IMPORT_FILE` names an exported file that a new server starts from. It is used only when `DATA_DIR` holds no data yet, otherwise ignored. Everyone must log in again after an import.

# Parked for later

- Members' own reminder settings: reminder days ahead (1–14) and turning reminders off, with `PATCH /me`. The reminder uses config `reminder_days` for everyone for now.
- `no_offer_days`: "do not offer me a place less than N days before" (0–30), skipping such members while they keep their position.
- `show_name`: members choosing to hide their name from other members, shown as "Another member".
- Membership expiry: `membership_expires` (YYYY-MM-DD, optional, editable by organisers), expired members blocked from signing up, the expiry message in `me` and in refusals, expired members skipped when a place comes up, organiser sign-up allowed for expired members.
- Trip `difficulty` grade (≤20 characters) and the `grade` filter on the trip list, case-insensitive.
- Read-only committee role: the `committee` flag on members, granting and revoking it, and committee views of `going` with full names and no phones.
- Last login time per member, shown to organisers in club time (or "never").
- Weekly repeating trips: `repeat_weekly` on `POST /trips`, up to a year ahead, with each occurrence an independent trip.
- Copying a trip: `POST /trips/{id}/copy` with a new `starts_at`, taking title, places, meeting point and grade.
- Calendar file: an `ics` field on trip mail (3 hours from the start, UID `trip-<id>@<host of PUBLIC_URL>`, SEQUENCE up 1 per change, none on cancellation).
- Delivered and opened tracking per email, and the per-member mail list (kind, subject, time, delivered, opened) on `GET /members/{id}`.
- The SMS text of a late offer to the member's phone (outbox kind `sms` and its template).
- Guest's own email address (`guest_email`) so the guest also gets the reminder.
- Bulk member add from a CSV file (`POST /members/import`, skipped rows reported, welcome email to each).
- The printable CSV of who is going on one trip (`GET /trips/{id}/going.csv`: name, phone, guest name).
- Attendance: organisers marking who turned up, and a per-member count of trips not turned up for.
- Filtering `GET /log` by member and date, and keeping the log for two years.