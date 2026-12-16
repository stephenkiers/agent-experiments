# Build record: walking club trip service (back end only)

## 1. Scope

**Built now:** members, login links, sessions, trips, sign-up, drop-out, waiting list, 24-hour offer rule, guests, reminder, empty-place alert, trip change and cancel mail, organiser acting for a member, mail failures, export/import, config, templates, README.

**Separate, later work (not in this build):** repeating and copied trips, text messages (SMS), calendar files, CSV import, CSV download of who is going, delivery/opened tracking, per-member preferences, committee role, membership expiry, last-login view, trip difficulty grade and grade filter. Section 17 records what the client said about how these will work, so the build leaves room for them.

**Requested but not specified (flag to client, do not invent):**
- After a trip, an organiser can mark who turned up, and each member has a count of trips they did not turn up for. No endpoint or fields were agreed.
- The trip list can be filtered by a date range. No parameter names were agreed.
- An organiser log, filterable by member and by date and kept two years, is mentioned. Its contents and any endpoint were not agreed. It is included in `GET /export` as `organiser_log`.

**Not offered:**
- One club per installation.
- No public listings and no webhooks.
- No per-IP limits.
- No limits on places per trip or number of trips.
- Any organiser can do anything on any trip.
- Names and phone numbers are never exposed publicly.

## 2. Technical basics

- Python 3, standard library only. `python3 server.py` starts it.
- It listens on `PORT`. All data lives under `DATA_DIR`, and that folder is the backup.
- JSON over HTTP. The endpoints the tests call are in `CONTRACT.md`.
- If `DATA_DIR/now.txt` exists, its content (ISO 8601, **UTC**) is the current time.
- One request is handled at a time. Every change is saved to disk before the reply, written to a temporary file and then renamed, so a kill leaves no half file.
- Exactly one person gets the last place. A confirmed sign-up survives a kill, and waiting order stays intact.
- Login tokens and sessions are stored only as hashes. Data files are readable only by the server's user (0600). Tokens are random 256-bit values.
- Storage is simple files behind a replaceable layer (implementer's choice).
- Corrupt data files at start-up: refuse to start with one plain line.
- Expired sessions and old tokens may be cleaned up (implementer's choice).
- CORS: every reply carries `Access-Control-Allow-Origin: *`. Allowed headers are `Authorization, Content-Type`. Allowed methods are `GET, POST, PATCH, DELETE, OPTIONS`. `OPTIONS` on any path answers 204 with no body and needs no login.
- No version prefix on endpoints.
- No server log beyond the outbox files. The outbox is never cleaned up.
- A short README covers start, stop, upgrade and restore.
  - Restore means putting the `DATA_DIR` folder back, or starting a fresh server with `IMPORT_FILE` set to an export.
- `GET /health` answers 200 `{"status": "ok"}`.

## 3. Configuration

**File:** `DATA_DIR/config.json`, not beside `server.py`. Missing file or missing keys take defaults. A bad file or an unknown timezone stops the server with one plain line.

| Key | Default |
|---|---|
| `timezone` | `"Europe/London"` (IANA name, shifts with daylight saving) |
| `reminder_days` | 2 (integer) |
| `reminder_hour` | 9 (integer, 0 to 23) |
| `empty_place_alert_hours` | 6 (number) |
| `late_window_hours` | 24 (number) |
| `guest_limit` | 1 (integer) |
| `claim_hours` | 24 (number) |
| `login_base_url` | `"https://club.example/login"` (login link is this value + `?token=<token>`) |
| `club_name` | `"The Walking Club"` |
| `club_contact` | value of `ORGANISER_EMAIL` (one address). Used when a trip has no contacts left. |

**Environment variables:**
- `PORT`, `DATA_DIR`.
- `ORGANISER_EMAIL`: this organiser is created on first start.
  - Name is the part of the address before the `@`, with no phone.
  - No welcome mail is sent. They log in by requesting a link like anyone else.
- `MAIL_SENDER`: names a Python module with `send(message)`. If unset, the default is the built-in module `mail_outbox`, which writes to `DATA_DIR/outbox/`. `message` is a dict with the same fields as an outbox file.
- `IMPORT_FILE`: path to a JSON file produced by `GET /export`.
  - It is read only at start-up and only when `DATA_DIR` is empty. Otherwise the server stops with one plain line.
  - It is normally unset and has no default.
  - A new server started with it and an empty `DATA_DIR` loads the export whole.

## 4. Time

- **Club time** is the `timezone` setting.
- `starts_at` is sent and returned as club-local ISO 8601 with no offset and no `Z`, e.g. `2027-05-01T08:00:00`.
- A value ending in `Z` or carrying an offset is refused with 400.
- Mail shows times 24-hour. `{when}` reads like `Saturday 2 May 2027, 08:00`.

## 5. Errors

- Every refusal is `{"message": "<plain sentence>"}` with no other field. This covers unknown paths (404), unsupported methods (405), unreadable JSON (400) and bodies over 64 KB (413).
- Status codes:
  - 400: bad input.
  - 401: not logged in.
  - 403: not allowed.
  - 404: not found.
  - 409: the trip's current state rules the request out (started, cancelled, place gone, duplicate).
  - 413: body over 64 KB, with a plain sentence.
- No session, or an ended or unknown session: 401 `Please log in again.`
- A member attempting an organiser-only action: 403 `Only organisers can do that.` It does not reveal whether the target exists.
- Refusing sign-up or drop-out on a started or cancelled trip uses a plain sentence such as `This trip has already started, so it can no longer be changed.` The cancelled version says the trip has been cancelled.

## 6. Login and sessions

- `POST /login/request`:
  - Always answers 200 `{}`, whether or not the address is a member, whether or not mail was sent, and whether or not the limit was hit.
  - A non-member or switched-off member gets no mail.
  - No usable email (empty or not address-shaped) is refused with 400.
- Every request sends a fresh link, and earlier links keep working until their own 7 days are up.
- A link lasts 7 days and may be used more than once. Neither link nor session duration is a setting.
- An unknown, garbled, expired or switched-off-member link gets: `This login link has expired. Please ask for a new one.`
- Rate limit: at most 3 links per email address per rolling hour, with the address compared ignoring case and spaces.
  - It counts every request, including non-members and ones that send nothing.
  - Over the limit, no mail is sent and the reply is unchanged. Nothing is limited per IP.
- A session lasts 90 days.
- `POST /logout` ends only that session at once. Any logged-in or dead session gets 200 `{}`, so a second logout is also 200.
- Switching off a member stops their sessions and links at once.
- Changing an organiser's role takes effect at once on open sessions.

## 7. Members

- Record: name 1 to 100 characters. Email is valid, up to 254 characters, stored lower-case and trimmed, and unique ignoring case and spaces. Phone is optional, up to 30 characters, made of digits, spaces and `+ - ( )`.
- `POST /members` (organiser):
  - Takes `name`, `email`, optional `phone` (default `""`), optional `organiser` (default false). It answers 201 `{"id": ...}`.
  - An address belonging to an active member gets 409 `There is already a member with that email address.`
  - Re-adding a removed member's address gives back their old id and returns 201. It updates name and phone to the new details, makes them active again, keeps past trips, and sends a new welcome mail.
  - A new member gets a welcome mail (kind `welcome`) with their first login link.
- `GET /me` (any logged-in person): 200 `{"id","name","email","phone","organiser"}`, with `phone` `""` when none.
- `GET /members/{id}` (organiser): 200 `{"id","name","email","phone","organiser","active"}`. A non-organiser gets 403.
- `GET /members` (organiser): 200 `{"members":[record,...]}`, ordered by id, including switched-off members with `active` false.
- `PATCH /members/{id}` (organiser): takes any of `name`, `phone`, `email`, `organiser` (boolean) and answers 200 with the updated record.
  - Unknown id gives 404. An email held by another active member gives 409.
  - On an email change the old address is not told and no link is sent. Links go to the new address and sessions keep working.
  - Taking the organiser role from the last organiser gives 409 `The club must always have at least one organiser.`
  - An organiser who is demoted or removed drops out of every trip's contacts.
- `DELETE /members/{id}` (organiser) switches the member off, not deleting.
  - It answers 200 `{}`, also when already switched off, and changes nothing in that case.
  - They can no longer log in, and past trips still show them. They get no email.
  - Their place, and their guest's, on each future trip is freed and passed on by the normal rules, including the 24-hour offer rule.
  - A removed member who is waiting simply drops off the list and everyone behind moves up one.
  - An organiser may remove themselves, and their session then ends at once. The last remaining organiser may never be removed (409, same sentence as above).
  - Records of former members are kept with the club's history.
  - Showing a member their data is done through `GET /members/{id}`.

## 8. Trips

- **Fields:**
  - `title` 1 to 200 characters.
  - `starts_at` club-local ISO 8601.
  - `places`: whole number of at least 1.
  - Optional `meeting_point`: text up to 200 characters, `""` if none.
  - `contacts`: list of member ids of active organisers, defaulting to the creating organiser.
  - Anything else invalid is refused with 400.
  - No other trip fields.
- A new trip, or a start time moved by an edit, cannot be in the past: 400 `The start time must be in the future.`
- Every trip returned carries `meeting_point`, `cancelled` (boolean) and `cancel_reason` (string, or null when not cancelled or no reason was given). Organisers also see `contacts` on `GET /trips/{id}`. Members never see `contacts`.
- `PATCH /trips/{id}` (organiser): accepts title, start, places, `meeting_point` and `contacts`, and answers 200 with the updated trip.
  - It refuses contacts who are not active organisers.
  - A started or cancelled trip cannot be edited: 409 with a plain sentence.
- **Lowering places** below the number already going removes nobody and emails nobody.
  - The trip stays over-full and takes no more sign-ups.
  - A drop-out moves nobody up until the trip is below the new number.
  - Waiting positions still count from 1.
- **Raising places:** the extra places go to the waiting in order, each emailed `moved_up`. Inside the last 24 hours (`late_window_hours`) they are offered to everyone waiting instead.
- **Change mail:** kind `changed` goes only when title, start time or meeting point actually changes. It goes to everyone going and waiting, once per edit however many fields changed. Changing only places or contacts sends none.
- `POST /trips/{id}/cancel` (organiser):
  - It takes `{}` or `{"reason": "<up to 500 characters>"}` and answers 200 with the trip.
  - Everyone going and waiting is emailed. The reason appears in the mail if given, otherwise the mail simply says the trip is cancelled.
  - The trip stays in `GET /trips` with `cancelled: true`.
  - Cancelling an already cancelled trip is 200 and sends no second mail. Cancelling a started trip is 409.
  - A cancelled trip cannot be signed up for, accepted or dropped out of. The refusal says it has been cancelled. Its reminder is never sent and open offers disappear.
- **Listing:**
  - `GET /trips` shows upcoming trips, soonest first, cancelled ones included. Equal start times are ordered by id.
  - `?include_past=true` also shows started trips. Any other value counts as not set.
  - Every trip in the list, and alone, carries `me`. An organiser's `me` shows their own status.
  - The list has only the common fields and `me`. `going`, `waiting` and `contacts` come only from `GET /trips/{id}`.
- `me` is `{"status": "going"|"waiting"|"offered"|"none", "position": <int, only when waiting>, "guest_name": <string, only when the member has a guest>}`.

## 9. Visibility

- **Member with a place:** `going` is a list of `{"name": "Mary O."}`, including their own entry. A guest is its own entry `{"name": "Guest of Mary O."}`. No `going_count` is sent.
  - Name format is the first word of the name plus the first letter of the last word. A one-word name is shown whole.
- **Member without a place:** `going` is `[]` and the trip carries `going_count`, equal to `places_taken` (guest counts 2).
- No member ever sees a `waiting` field, the waiting list or its length.
- **Organiser view:** each entry in `going` and `waiting` is `{"member_id","name","phone","guest_name","guest_email"}`, with `""` when none. A `waiting` entry also has `offered` (boolean, true while they hold an open offer). Organisers see full names and phone numbers.
- `places_taken` counts people with a place, a guest counting 2, never the waiting list.
- Mail never carries anyone else's phone number or email address. It carries the trip, its time and the recipient's own status. Phone numbers must not get around.

## 10. Sign-up and drop-out

- `POST /trips/{id}/signup`: body takes optional `member_id` (organiser only), `guest_name` (1 to 100 characters) and `guest_email` (optional, checked like a member's).
  - Replies are 200 `{"status":"going"}` or `{"status":"waiting","position":n}`. When a guest is added to a going member it is `{"status":"going","guest_name":"<name>"}`.
  - Signing up when full or over-full puts the person last on the waiting list. Positions count from 1 with no gaps.
  - Signing up when already going or waiting is 200 with the current state, the same as the first reply. No second place is taken.
  - There is no mail for an ordinary sign-up or for joining the waiting list.
  - Signing up for a started or cancelled trip is refused (409). There is no other deadline.
- `POST /trips/{id}/dropout`: body takes optional `member_id` (organiser only) and `guest_name`.
  - A full drop-out answers 200 `{"status":"none"}`.
  - A drop-out that carries any `guest_name` removes only the guest, whatever name is given. With no guest it is a plain 200 with current state.
  - After a guest-only drop-out or a repeat call, the reply is the current state in signup shape (`{"status":"none"}` for someone not signed up).
  - A started or cancelled trip is refused (409).
- **Organiser acting for a member** (`member_id`):
  - The places limit still applies, so the member waits if full.
  - The member is emailed (kind `organiser_action`) naming the organiser and saying what happened: going, waiting at which position, or taken off the trip. It is sent even if waiting.
  - An ordinary member sending `member_id` gets 403. An unknown or switched-off `member_id` gets 404 and nothing is done.
  - Members act only for themselves.

## 11. Guests

- One named guest per trip (`guest_limit` 1). The guest takes a place and counts 2 in `places_taken`. The guest never holds a place alone.
- A guest is added with `guest_name` on sign-up, or later with a second `POST /trips/{id}/signup` carrying `guest_name`.
- A guest may have their own email (`guest_email`) and then gets the reminder too.
- A member who is only waiting can add a guest. They then wait together as one entry needing two places.
- A going member adding a guest when no spare place exists gets 409 `There is no room for a guest on this trip.` The member keeps their place and the guest does not wait.
- A member who already has a guest signing up with a different guest name gets 200 with their current state. The guest is not replaced.
- A guest leaves when the member leaves. When both leave together, both places are freed and passed on one after the other by the normal rules.
- A member can take their guest off without dropping out. The freed place is passed on like any other.

## 12. Waiting list and promotion

- Promotion is strictly first come, first served, with no priorities.
- **Outside the last 24 hours** (`late_window_hours`): when a place frees, the first waiting person is moved straight to going and emailed `moved_up`, with nothing to confirm and no organiser involved. The mail names the trip, gives its date and says how to drop out.
- **Pair rule** (a waiting member with a guest needs two places):
  - If one place frees and a pair is first, the next single behind gets it and the pair keeps first position.
  - If only pairs are waiting, the place is offered to them one at a time in waiting order.
  - Each has `claim_hours` (24) to claim it and may take it without the guest. Unclaimed, it passes to the next.
- **Inside the last 24 hours** (also when a place is freed by drop-out, a raised place count or a removal): no automatic promotion.
  - Everyone waiting is emailed (kind `offered`), and the first to `POST /trips/{id}/accept` gets the place.
  - The mail says to accept with `POST /trips/{id}/accept`, and `me` shows `offered`.
  - The offer stays open until the trip starts.
  - A late offer is sent once for each place that opens. Someone already offered is not emailed again for the same free place.
  - When one drop-out frees several places, all waiting are offered and the first accepts take them in order of arrival, one place each (two for a pair).
  - Anyone offered who did not get it stays waiting in the same position. When the last open place is taken, each other person offered it gets a `place_gone` email.
- **Accept:** `POST /trips/{id}/accept` takes `{}`.
  - 200 `{"status":"going"}` on success, and the winner's repeat accept is also 200 `{"status":"going"}`.
  - A member with a guest when only one place is free still gets the place without the guest, and the reply is `{"status":"going","guest_name":""}`.
  - A late accept gets 409 with a plain `message` saying the place has gone.
  - Someone not waiting, or when no offer is open (outside the last 24 hours), gets 409 with a plain sentence.
  - A cancelled trip is refused as in section 8.
- **Empty-place alert** (`empty_place_alert_hours`, 6):
  - If a non-cancelled trip still has at least one free place 6 hours before start, even with nobody waiting, the trip's contacts (or `club_contact`) are emailed once.
  - It is not sent again if the start is moved.

## 13. Reminders

- One reminder, on the calendar date `reminder_days` (2) before the start, at `reminder_hour` (9:00) club time, not exactly 48 hours before.
- It goes only to people with a place, never to the waiting list. It goes to each going member, and to their guest if the guest has their own email.
- It states the meeting point (`still to be confirmed` if none) and the start time, and says how to drop out.
- Anyone who gets a place after the reminder time has passed, by signing up or moving up, gets the reminder at once, one time. A moved-up person gets the moved-up mail and the reminder together.
- If a start moves so the reminder time has passed and none was sent for the trip yet, the going get it at once.
- If the start moves later after the reminder was sent, no second reminder goes. If the reminder time falls in the future again, anyone who already had one is not sent another. A not-yet-sent reminder goes at the right time for the new start.
- Each reminder is sent exactly once through restarts and clock jumps. If the server was off or the clock jumped past the time, it goes on the next check for trips not yet started. Nothing is sent for a trip that has started.

## 14. Mail

- Kinds: `login`, `welcome`, `moved_up`, `offered`, `place_gone`, `changed`, `cancelled`, `organiser_action`, `empty_place_alert`, `reminder`.
- No mail for ordinary sign-up, joining the waiting list, or removal of a member. Organisers are not notified of sign-ups, drop-outs or full trips.
- **Outbox file:** `DATA_DIR/outbox/<6-digit running number>-<kind>.json`, e.g. `000001-login.json`. Fields are `to`, `subject`, `body`, `kind`, `reply_to`.
  - `reply_to` is a list of address strings. For mail about a trip it is the trip's contacts (or `club_contact`). For mail not about a trip it is `club_contact`, never an empty list.
  - Mail comes from the club's own address.
- **Failures:** if sending fails, the action still succeeds and nothing is retried.
  - The failed mail is written to `DATA_DIR/mail_failed/<6-digit running number>-<kind>.json` with the outbox fields plus `error` (string) and `failed_at` (ISO 8601 UTC).
  - `GET /mail/failures` (organiser only) answers 200 `{"failures":[{"to","subject","body","kind","reply_to","error","failed_at"},...]}`, oldest first.
- **Templates:** `templates/<kind>.txt` beside `server.py`, one per kind (the ten above). The first line is `Subject: <text>`, then a blank line, then the body. The secretary will edit them.
  - Allowed placeholders: `{club_name}`, `{name}`, `{title}`, `{when}`, `{meeting_point}`, `{reason}`, `{link}`, `{organiser}`, `{position}`, `{what_changed}`, `{dropout_help}`.
  - `{reason}` is empty when none was given.
  - A missing template or an unknown placeholder stops the server at start-up with one plain line.

## 15. Export and import

- `GET /export` (organiser only) answers 200 with one JSON object with keys `version` (integer 1), `exported_at` (ISO 8601 UTC), `config` (effective settings), `members`, `trips` (each with going, waiting order, guests, offers and reminder-sent flag), `organiser_log` and `mail_failures`.
- It is the only way data leaves the system. Names and phone numbers are never exposed publicly.

## 16. Organiser-only summary

`POST /members`, `GET /members`, `GET /members/{id}`, `PATCH /members/{id}`, `DELETE /members/{id}`, `POST /trips`, `PATCH /trips/{id}`, `POST /trips/{id}/cancel`, `member_id` on sign-up/drop-out, `GET /mail/failures`, `GET /export`. Organisers can make and demote other organisers through `POST /members` and `PATCH /members/{id}`.

## 17. Deferred work (record only, not built now)

- **Repeat/copy trips:** weekly or every N days until a date, up to 52 times. All occurrences are created up front, each its own trip with its own sign-ups. A copy keeps title, places, meeting point and contacts with a new date. Trips get a difficulty grade, and the list can be filtered by grade.
- **SMS and calendar files:** a late offer is also sent as a text. It goes in the outbox as kind `sms` with `to` as the phone number. A member with no phone gets the email only. Calendar files go in an `attachments` field of trip emails.
- **Tracking:** written to the outbox counts as delivered. The sender can report opened or bounced, with no tracking pixel. Organisers see it per member.
- **Per-member preferences:**
  - Reminder days ahead, 0 to 14 or off, replacing the club default. Moved-up mail still goes out.
  - "No offers less than N days before a trip."
  - Choice to hide one's name from other going members. A hidden member shows as `A member` and still counts in `places_taken`.
- **Ineligible waiting members** (expired or blocked by a preference): skipped silently and keep their position. An organiser acting on their behalf can override both.
- **Committee role:**
  - A `role` on `POST /members` that an organiser can change, one role per person, applied at once.
  - Read-only: sees every trip and who is going, sees full names but no phone numbers, and can change nothing.
- **Membership expiry:** a member cannot sign up after their expiry date. Only sign-up is blocked, with a plain sentence saying their membership has expired.
- **CSV import** (organiser only): adds good rows and reports bad ones. **CSV download** of who is going on one trip (organiser only) for printing. Exports neutralise cells starting with `=`, `+`, `-` or `@`.
- **Last login** shown to organisers per member.