# Build record: walking club trip service (back end only)

## 1. Scope and constraints

- One club of about 200 members, one server holding one club. Another club or section gets a separate installation.
- Back end only. Someone else builds the screens.
- Python 3, standard library only. `python3 server.py` starts it.
- JSON over HTTP. The endpoints the tests call are in `CONTRACT.md`, which wins wherever it differs from this record. Endpoint and field names this record leaves open are the builder's choice.
- Out of scope: money and payments, trip leaders limited to their own trips, non-member sign-ups other than a named guest, priority members, per-member limits, a cap on waiting list length, more than one club, erasing or anonymising people, and any action log beyond the organiser log in section 15. Unknown extra fields in request bodies are ignored, never stored and never returned. Only the fields in this record are built.
- Nothing is imported at the start. Organisers add members and trips themselves.

## 2. Environment variables

| Variable | Meaning |
|---|---|
| `PORT` | Port to listen on. |
| `DATA_DIR` | Where all data lives. |
| `ORGANISER_EMAIL` | Required. The server refuses to start without it, with a plain line. |
| `MAIL_SENDER` | Import name of a module with `send(message)`. Default `outbox_sender`, a module in the repository root that writes the outbox files. |
| `PUBLIC_URL` | Public link host. Default `https://club.example`. |
| `ALLOWED_ORIGINS` | Comma-separated list of allowed origins. Default none, which means no cross-origin access. |
| `IMPORT_FILE` | A previous export to start a new server from. Used only when `DATA_DIR` holds no data yet. Otherwise ignored. Everyone must log in again after an import. |

- The server listens only on 127.0.0.1. A proxy in front handles HTTPS.
- If `DATA_DIR/now.txt` exists, its content (ISO 8601, UTC) is the current time. If it exists but cannot be read or understood, the real clock is used for that moment.

## 3. `DATA_DIR/config.json`

The secretary edits this file, and the volunteer who runs the server restarts it. Every key is optional and checked at start. An invalid value stops the server with a plain line naming it.

| Key | Default |
|---|---|
| `timezone` | `Europe/London` (an IANA zone, following daylight saving) |
| `reminder_days` | 2 |
| `reminder_hour` | 9 |
| `empty_place_alert_hours` | 6 |
| `late_window_hours` | 24 |
| `guest_limit` | 1 (guests per trip) |
| `claim_hours` | 24 |
| `club_name` | none |
| `club_contact` | none (an address) |

- Fixed, not settings: login link life of 7 days, session life of 90 days.
- "Club time" is `timezone`. Every time shown anywhere is club time, so 9:00 means 9:00.

## 4. Storage, durability, security

- All data lives under `DATA_DIR`: trips, members, sign-ups, waiting lists, sessions, login tokens, reminder state, mail records, `outbox/`, `failures/`.
- Everything survives a crash or restart. A confirmed sign-up survives the server being killed.
- Files are written so a crash never leaves a half file. Files are owner-only (0600, directories 0700).
- Login and session tokens are stored hashed.
- Nothing is erased. Members are switched off, not deleted. Trips, members, mail and outbox files are kept indefinitely with no cleanup. The organiser log is kept for two years.
- Requests are handled so that, whatever the load, exactly one of several simultaneous requests for the last place gets it, and no confirmed sign-up is ever lost.
- Request bodies over 64 KB get 413.
- Line breaks are removed from anything placed in an email subject or header.
- There is no rate limit by source address.
- Organisers see only a member's last login time, never session or token details.
- The volunteer who runs the server copies `DATA_DIR` every night and restores it when needed.
- If every organiser is lost, the volunteer sets `ORGANISER_EMAIL` to a working address and restarts the server. At start the server makes sure a member with that address exists as an organiser, created if absent. The first organiser is created with the name "Organiser" and no phone, until edited. A switched-off first organiser cannot log in.

## 5. CORS

- When the request `Origin` is in `ALLOWED_ORIGINS`, reply with `Access-Control-Allow-Origin` set to that origin and allow the `Authorization` and `Content-Type` headers.
- Answer `OPTIONS` with 204.
- Otherwise send no CORS headers.

## 6. Errors

- Every refusal has a 4xx status and the body `{"message": "<plain sentence>"}`, with no other fields.
- Every `message` is a full plain sentence in everyday words, with no field or code names in it (no `guest_name`, no `starts_at`).
- The same problem always gets the same wording.
- Statuses:
  - 400: bad or malformed input, invalid JSON, a field of the wrong kind, a bad date, an empty or invalid value.
  - 401: no valid session (missing, unknown, expired or logged-out). The message asks the person to log in again.
  - 403: not allowed, including an expired membership trying to sign up.
  - 404: trip or member does not exist.
  - 409: conflict with current state.
  - 413: body over 64 KB.
- Fixed wording:

| Case | Status | Message |
|---|---|---|
| Organiser-only action by a non-organiser | 403 | "Only organisers can do this." |
| Bad, unknown or expired login link, or the link of a switched-off member | 401 | "This link has expired or is not valid. Please ask for a new one." |
| Duplicate `POST /members` | 409 | "A member with that email address already exists." |
| Removing or demoting the last active organiser | 409 | "The club must keep at least one organiser." |
| Drop-out after the start | 409 | "This trip has already started, so you cannot drop out." |
| Sign-up for a cancelled trip | 409 | "This trip has been cancelled, so you cannot sign up." |
| Guest added to a full trip | 409 | "The trip is full, so a guest cannot be added." |
| Late accept | 409 | "Sorry, that place has already been taken." |
| Accept with nothing on offer | 409 | "There is no place on offer for you on this trip." |
| Member sends `member_id` | 403 | "Only organisers can sign other people up." |
| Expired member signs up | 403 | "Your membership has expired, so you cannot sign up. Please contact an organiser." |

- Sign-up after the start is refused with 409 and a plain message that the trip has started.
- An organiser naming an unknown member gets 404. A switched-off member gets 409 with a plain message.

## 7. Roles and members

**Roles**
- Roles are member, organiser and a read-only committee. A person with both organiser and committee is treated as an organiser.
- Any organiser can do anything on any trip.
- Committee can log in, log out and read trips and who is going, with full names and never phone numbers. They cannot see the waiting list and can change nothing.
- Organisers add, demote and remove organisers, themselves included. They also grant and revoke committee.
- Demotion takes effect at once.
- An organiser may demote or switch off themselves while another active organiser remains.
- Removing or demoting the last active organiser is refused.
- An organiser can sign up for trips like any member.

**Member record**
- Fields: `id`, `email` (trimmed and lower-cased), `name`, `phone`, `organiser`, `committee`, `membership_expires` (`YYYY-MM-DD` or null), `active` (false when switched off), `last_login` (`"YYYY-MM-DD HH:MM"` in club time, or `"never"`).
- Emails are compared ignoring case and spaces and are unique.
- Name is at most 100 characters.
- Each member also has a count of trips they did not turn up for (see section 16).
- Members see their own details. Only organisers change them.

**Endpoints**
- `POST /members` (organiser-only) takes `email`, `name`, `phone`, `organiser`, and optional `committee` (default false) and `membership_expires`. It replies 201 `{"id": ...}`.
  - An empty name, an empty email or a non-address email gets 400.
  - A duplicate address gets 409, including for a switched-off member. An organiser switches them back on instead.
  - The new member is sent a `welcome` email carrying their first login link.
- `GET /members` (organiser-only) replies 200 `{"members": [<member>, ...]}`.
- `GET /members/{id}` (organiser-only) replies with the member plus `mail`, a list of `{"kind", "subject", "sent_at", "delivered", "opened"}` for that member's emails. `delivered` and `opened` are `"unknown"` with the outbox writer.
- `PATCH /members/{id}` (organiser-only) accepts `email`, `name`, `phone`, `membership_expires` (null clears it), `organiser` and `committee`, and replies 200 with the member.
- `DELETE /members/{id}` (organiser-only) switches the member off and replies 200 `{}`.
  - Sessions and login links stop working at once.
  - All their places on future trips, waiting ones included, and their guest are freed and passed on by the normal rules.
  - Past trip lists still show them. They get no email.
  - Switching off someone already off is a harmless 200.
- `POST /members/{id}/activate` (organiser-only) switches a member back on and replies 200 `{}`.
- `POST /members/import` (organiser-only) takes a `text/csv` body with the header `email,name,phone,membership_expires`.
  - It replies 200 `{"added": [<ids>], "skipped": [{"row": <number, header is row 1>, "message": "<plain sentence>"}]}`.
  - Good rows are added and bad or duplicate rows are skipped.
  - Each added member gets the `welcome` email with a first login link, as when added singly.

**Membership expiry**
- `membership_expires` is optional, and absent means no expiry. It is the last day of membership and counts to the end of that day in club time.
- An expired member can still log in, see trips, drop out and get mail. They are only blocked from signing up themselves.
- Their existing places stay.
- Their `me` on a trip carries a `message` with the expiry sentence from section 6.
- An organiser can still sign up an expired member, but not a switched-off one.

## 8. Login and sessions

- `POST /login/request` takes an email.
  - Missing or malformed gets 400 with a plain message.
  - Any well-formed address, whether member, unknown, switched off or over the limit, gets the same 200 `{"message": "If that address belongs to a member, a login link has been sent."}`. Mail is sent only to an active member within the limit.
  - Unknown addresses are never created.
- Limit: 3 requests per email address per rolling 60 minutes, with the address compared ignoring case and spaces. Requests for non-members count. The 4th and later get the normal reply and no mail.
- The link in the `login` and `welcome` mail is `<PUBLIC_URL>/login?token=<token>`.
- A link is valid for 7 days from its creation and can be used more than once. A new request does not cancel earlier links, and each lasts its own 7 days.
- `POST /login` exchanges a token for a session. A bad token gets 401 with the link message from section 6.
- A session lasts 90 days and is sent as `Authorization: Bearer <session>`.
- `POST /logout` (any logged-in person, body `{}`) ends the calling session at once and replies 200 `{}`.
- Each login updates the member's `last_login`.

## 9. Member settings

- `GET /me` (any logged-in person) replies 200 with `id`, `email`, `name`, `phone`, `organiser`, `committee`, `membership_expires`, `reminder_days`, `reminders`, `show_name` and `no_offer_days`.
- `PATCH /me` takes any of the last four, ignores everything else, and replies 200 with the same body as `GET /me`.

| Field | Meaning | Range | Default |
|---|---|---|---|
| `reminder_days` | days ahead the reminder comes | 1–14 | config `reminder_days` (2) |
| `reminders` | `false` means no reminder at all | true/false | true |
| `show_name` | whether other going members see their name | true/false | true |
| `no_offer_days` | "do not offer me a place less than N days before a trip" | 0–30 (0 means no restriction) | 0 |

## 10. Trips

**Fields**
- `id`, `title` (at most 200 characters), `starts_at`, `places` (a whole number of at least 1, no maximum), `meeting_point` (at most 200 characters), `difficulty` (optional free-text grade of at most 20 characters, otherwise null), `cancelled`, `contacts` (a list of member ids), `places_taken`, `me`.
- `starts_at` is accepted as ISO 8601 and must carry a time zone or `Z`. Without either it is refused. It is returned in club time with its offset, never UTC.
- A start of exactly now counts as past.
- `contacts` is returned only to organisers. It starts as the organiser who made the trip, and organisers can change it.

**`POST /trips`** (organiser-only)
- Required: `title`, `starts_at`, `places`, `meeting_point`. Optional: `difficulty`, `contacts`, `repeat_weekly`.
- `starts_at` must be in the future.
- `repeat_weekly` is a whole number of at least 1 and counts the first trip. It is refused unless every occurrence starts within one year of the first.
- Each occurrence keeps the same clock time in club time across daylight-saving changes. Each is an ordinary independent trip.
- Reply: 201 `{"id": <first id>, "ids": [<every id>]}`. `ids` is always present.

**`PATCH /trips/{id}`** (organiser-only)
- Accepts any of `title`, `starts_at`, `places`, `meeting_point`, `difficulty`, `contacts`, and replies 200 with the whole trip as an organiser sees it.
- The same checks apply as at creation: a past start or fewer than 1 place is refused.
- Editing a cancelled trip or a trip that has started is refused.
- Reminders follow a changed start time.
- Raising `places` promotes waiting people, in order, by the normal rules, and each gets `moved_up`.
- Lowering `places` below the number going removes nobody:
  - The trip stays over-full and takes no new sign-ups. Newcomers wait, with positions still counting from 1.
  - A drop-out moves nobody up until the number going is below `places`.
- If the start is moved so the trip is no longer inside the late window, open offers end and any free place goes to the first eligible waiting person by the normal rules.

**`POST /trips/{id}/cancel`** (organiser-only)
- Body is `{}` or `{"reason": "..."}`. The reason is optional and at most 500 characters. Reply is 200 `{}`.
- The trip stays in the list with `cancelled: true` and takes no more sign-ups.
- Everyone going or waiting gets a `cancelled` email, which includes the reason if given.
- Cancelling an already-cancelled trip is a harmless 200 with no second email.

**`POST /trips/{id}/copy`** (organiser-only)
- Body is `{"starts_at": "..."}`, and the new start must be in the future. Reply is 201 `{"id": ...}`.
- It takes the title, places, meeting point and grade of the original, and none of its people.
- `contacts` follows the creation rule: it starts as the organiser making the copy.
- The copy is an ordinary independent trip.

**`GET /trips`**
- Lists trips soonest first, with no pagination.
- Past trips are left out unless `include_past=true`. Cancelled trips stay, marked `cancelled: true`.
- `from` and `to` are `YYYY-MM-DD`, whole days in club time, with both ends included. A bad date gets 400.
- `grade` matches `difficulty` ignoring case.
- Each item has the base fields, `meeting_point`, `difficulty`, `cancelled`, `places_taken` and `me`. The `going` and `waiting` lists appear only in `GET /trips/{id}`.

**`GET /trips/{id}`** (visibility)
- Member with a place:
  - `going` is `[{"name": "Mary O."}]`, the others only, with no ids.
  - Names are the first word plus the initial of the last word. A one-word name is shown whole. A member with `show_name` false appears as "Another member".
  - They also see `places_taken`.
  - They never see the waiting list or its length, and other members never see guests.
- Member without a place: `places_taken` only. There is no `going` key and no `waiting` key.
- Committee: `going` is `[{"member_id", "name"}]` with full names and no phones, and no `waiting` key.
- Organiser:
  - `going` and `waiting` entries are `{"member_id", "name", "phone"}`.
  - A `going` entry also has `guest_name` when that member has a guest.
- An organiser or committee member who is going has the same `me` as anyone, and also sees the full lists.

**`me` on a trip**
- `{"status": "going"|"waiting"|"offered"|"none"}`, plus `position` when waiting, `guest_name` when there is a guest, and `message` (the expiry sentence) when the membership has expired.
- Someone who dropped out or was never on the trip shows `"none"`.
- `position` updates as people ahead leave.

**`places_taken`**
- It counts every person with a place, guests included. It can exceed `places` after a trip is made smaller.

**`GET /trips/{id}/going.csv`** (organiser-only)
- Content type `text/csv`, header `name,phone,guest_name`, one row per person going.

## 11. Sign-up, drop-out, waiting list

**Waiting list**
- Strictly first come, first served, with no priority, no per-member limits and no cap on the list.
- Positions count from 1 per entry. A member and guest booking is one entry.

**`POST /trips/{id}/signup`**
- Body is `{}` for yourself. It may carry `guest_name` and optional `guest_email` (the guest's own address, so the guest also gets the reminder). An organiser may add `member_id`.
- Replies are 200 `{"status": "going"}` or 200 `{"status": "waiting", "position": N}`.
- If there is a free place, the member goes. If the trip is full or over-full, they join the back of the waiting list.
- Repeating a sign-up is an idempotent 200 returning the current state (including waiting and position), and takes no second place. Adding a guest to someone already going replies `{"status": "going"}`.
- Signing up after the start, or for a cancelled trip, is refused (409). There is no cutoff before the start.
- A member who dropped out may sign up again. If they land on the waiting list, they go to the back.
- Committee-only people cannot sign up and get 403.

**`POST /trips/{id}/dropout`**
- Body is `{}`, `{"guest_only": true}`, or for organisers `{"member_id": ...}`.
- The reply is 200 `{"status": "none"}`, or `{"status": "going"}` after `guest_only`.
- Dropping out when not signed up is an idempotent 200 `{"status": "none"}`. Dropping out of a cancelled trip is a harmless 200 that changes nothing.
- Dropping out after the start is refused (409) and the member stays going.

**Guests**
- One guest per trip (`guest_limit`), named by `guest_name` in the same booking as the member, so the booking takes 2 places. A member may bring their own guest.
- Only the member is emailed. The guest gets only the reminder, if they have an email.
- A booking with a guest needs 2 free places. If fewer are free, the member and guest wait together as one entry.
- A guest never waits alone. Adding a guest to an already-going member by a second signup with `guest_name` succeeds if a place is free. Otherwise it gets 409 "The trip is full, so a guest cannot be added."
- `guest_only` drop-out keeps the member's own place and frees the guest's place, which is passed on like any other free place.

**Organiser acting for a member**
- A `member_id` in the body makes the organiser act for that member. Without it the organiser acts for themselves, like any member.
- The member is emailed (`placed_by_organiser` or `removed_by_organiser`), and the email says which organiser did it.
- Unknown or switched-off members are refused.
- A member sending `member_id` gets 403. A member may send `guest_name` for their own guest.

**Promotion when a place opens**
- Outside the late window, the first eligible waiting person gets the place automatically and is emailed `moved_up`, with no confirming and no organiser approval. The email names the trip, gives its date and says how to drop out.
- Skipped, keeping their position:
  - an expired member,
  - a member whose `no_offer_days` is set and the trip is closer than that many days,
  - a switched-off member (their places are freed anyway).
- If the first waiting entry is a pair and only one place is free, the first single waiting behind them takes the place and the pair stays first.
- No email goes out when a waiting position changes.

**Late window** (last `late_window_hours`, 24, before the start)
- When a place is free and people are waiting, nobody is promoted automatically. Every eligible waiting person is emailed an `offer`. Anyone with a phone number also gets an `sms`.
- Eligibility uses the same skip rules as above. Their `me` shows `"offered"`.
- The offer stays open until the trip starts.
- When the clock reaches 24 hours before the start and places are already free with people waiting, the offers go out at that moment.
- A new sign-up in the window joins the back of the waiting list and is sent the offer too. After that they can accept like anyone else waiting.
- `POST /trips/{id}/accept` (body `{}`, for members and for organisers acting for themselves) is the acceptance. The first to accept gets the place, and the reply is 200 `{"status": "going"}`.
  - The winner repeating it, or anyone already going, gets 200 `{"status": "going"}`.
  - A later accepter gets 409 "Sorry, that place has already been taken."
  - Someone with nothing on offer gets 409 "There is no place on offer for you on this trip."
- Everyone else who was offered is emailed `offer_taken` once the place is taken.
- If the place is still empty `empty_place_alert_hours` (6) before the start, an `empty_place` email goes to the trip's `contacts`, or to `club_contact` if no contacts are left. It is sent once per trip and not again if the place is later filled and freed.

## 12. Reminders

- One reminder per person per trip. The same rule applies to every trip.
- It is sent `reminder_days` (the member's own setting, else the config value) before the trip, at `reminder_hour` club time. The offset is counted from the day of the trip in club time.
- It goes only to people with a place, and to a guest who has their own email. It never goes to people waiting.
- It states the meeting point and the start time, and says how to drop out.
- A member with `reminders` false gets none at all, including the immediate one.
- If the reminder time has already passed, it goes at once, once. This covers:
  - a trip created or rescheduled inside the window,
  - a member's `reminder_days` larger than the trip's lead time,
  - a member changing their setting after the time has passed, unless one was already sent,
  - someone who gets a place after the reminder time (by signing up, being moved up or accepting an offer).
- Each reminder is sent exactly once to each person with a place, never twice and never missed, however the clock jumps and across restarts. After a restart or clock jump, an unsent reminder goes.
- A reminder follows a changed start time only if it has not yet been sent. If the trip is rescheduled after the reminder has gone, nobody is reminded again.
- Started or cancelled trips get no reminder.

## 13. Email

**Kinds and recipients**

| Kind | Sent when |
|---|---|
| `login` | A login link is requested. |
| `welcome` | A member is added, singly or by CSV import. It carries their first login link. |
| `reminder` | See section 12. |
| `signup` | A member signs up and gets a place. |
| `waiting` | A member joins the waiting list. It includes their position. |
| `moved_up` | A waiting member gets a place. |
| `offer` | A place is offered in the late window. |
| `offer_taken` | The offered place was taken. It goes to the others who were offered. |
| `cancelled` | A trip is cancelled. It goes to everyone going or waiting. |
| `changed` | Title, start time or meeting point changes. It goes to everyone going or waiting. |
| `placed_by_organiser` | An organiser signs a member up. |
| `removed_by_organiser` | An organiser drops a member out. |
| `empty_place` | See section 11. It goes to the trip's contacts. |
| `sms` | See below. |

- If several of title, start time and meeting point change in one edit, one `changed` email lists all of them. A change to `places` alone sends none.
- Emails go only to the member concerned, and to nobody else. Organisers are not emailed about sign-ups or drop-outs.
- Switched-off members get no email. Expired members still do.
- The `sms` is a second outbox file for a late offer. Its `to` is the member's phone number, its kind is `sms`, and its body is short. A member with no phone gets the email only.

**Outbox file**
- Each mail is one JSON file in `DATA_DIR/outbox/` with `to`, `subject`, `body`, `kind`, `sent_at` (ISO 8601 UTC, e.g. `2027-05-01T08:00:00Z`) and `reply_to`.
- `reply_to` is a list of addresses. For trip mail it is the trip's contacts' addresses, or `club_contact` if none are left. Other mail uses `club_contact`.
- Mail about a trip, except cancellation mail, also has `ics`, a string holding a calendar entry. Cancellation mail and `sms` have no `ics`.

**Calendar entry**
- UID is `trip-<trip id>@<host of PUBLIC_URL>`, so the same trip always has the same identity.
- SEQUENCE goes up by 1 on each change.
- It lasts 3 hours from the start.

**Templates**
- One file per kind at `templates/<kind>.txt`, in a `templates/` folder beside `server.py` (not under `DATA_DIR`). The kinds are login, welcome, reminder, signup, waiting, moved_up, offer, offer_taken, cancelled, changed, placed_by_organiser, removed_by_organiser, empty_place and sms.
- Layout: the first line is `Subject: <text>`, then a blank line, then the body.
- Blanks are `{name}`-style: `{name}`, `{trip_title}`, `{start}`, `{meeting_point}`, `{position}`, `{reason}`, `{changes}`, `{organiser}`, `{login_link}`, `{club_name}`, `{public_url}`. Times in `{start}` are club time.
- Templates are read at start. A missing file stops the server with a plain line naming the file. The secretary edits them, and the volunteer restarts the server.

**Sender module**
- `MAIL_SENDER` names an importable module with `send(message)`, and the default writes the outbox files. The club's volunteer will write a real sender when a provider is chosen.
- The sender module reports `delivered` and `opened`. With the outbox writer both stay `"unknown"`. There is no tracking pixel.
- Organisers see them per member on `GET /members/{id}`.
- Mail kinds may grow, and each new kind gets its own template file.

## 14. Mail failures

- If a mail cannot be written, the action that caused it still succeeds. The failed mail is kept in `DATA_DIR/failures/` with its error. There is no automatic retry.
- `GET /mail/failures` (organiser-only) replies 200 `{"failures": [{"to", "kind", "subject", "body", "error", "failed_at"}]}`. For kinds `login` and `welcome`, `body` is left out, so the link is not shown.

## 15. Organiser log

- Anything an organiser does for a member is recorded with who, what and when, and kept for two years.
- `GET /log` (organiser-only) lists it, filterable by member and by date. Parameter names are the builder's choice.

## 16. Attendance

- An organiser can mark who turned up for a trip. Each member has a count of trips they did not turn up for, shown to organisers with the member's details.
- Endpoint and field names are the builder's choice.

## 17. Export

- `GET /export` (organiser-only) replies 200 `{"version": 1, "members": [...], "trips": [...], "mail": [...], "failures": [...], "log": [...]}`.
- It leaves out sessions and login tokens, and the bodies of login-link mail (`login` and `welcome`). Everything else comes out whole.
- It is the way to leave the service. A new server starts from it with `IMPORT_FILE`.
- If someone asks for their data, an organiser handles it by hand.