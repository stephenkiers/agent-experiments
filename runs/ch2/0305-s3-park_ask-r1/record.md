# This ticket

## Runtime, settings and storage
- Python 3, standard library only. `python3 server.py` starts it.
- The server listens on 127.0.0.1 only, on the port in `PORT`. HTTPS is left to a proxy in front.
- All data lives under `DATA_DIR`. If `DATA_DIR` is not set or not usable, startup is refused with a plain line.
- Trips, members, signups, waiting lists, sessions, login tokens, mail records and reminder/alert/offer state survive a crash or restart.
- A confirmed sign-up is on disk before the reply is sent, so it survives the server being killed.
- Data files are written so a crash never leaves a half file (write a temp file, then rename). Files and directories are owner-only (0600 and 0700).
- Login and session tokens are stored hashed.
- Trips, members and emails are kept indefinitely. There is no cleanup of the outbox and no server log beyond the data itself.
- One club, about 200 members, one server holding one club.
- Requests are handled so that, whatever the load, exactly one of several simultaneous requests for the last place gets it. No confirmed sign-up is ever lost.
- If `DATA_DIR/now.txt` exists, its ISO 8601 UTC time is the current time. If it exists but cannot be read or understood, the real clock is used for that moment.
- Time-driven actions (reminders, offers at the 24-hour mark, empty-place alert) happen when the clock reaches them, including after a restart or a clock jump. This is checked on a timer and on each request.
- `ORGANISER_EMAIL` is required. Without it the server refuses to start with a plain line. At start, that address is made an active organiser. If it is not yet a member, it is created with name "Organiser" and no phone, until edited. Recovery when every organiser is lost is to set `ORGANISER_EMAIL` to a working address and restart. The first organiser can log in only while switched on.
- `DATA_DIR/config.json` is optional. All keys are optional, read at start, and checked at start. An invalid value stops the server with a plain line naming it.

| Key | Default |
|---|---|
| `timezone` | IANA zone, `Europe/London`, following daylight saving; this is "club time" |
| `reminder_days` | 2 |
| `reminder_hour` | 9 |
| `empty_place_alert_hours` | 6 |
| `late_window_hours` | 24 |
| `guest_limit` | 1 |
| `claim_hours` | 24 |
| `club_name` | none |
| `club_contact` | none |

- The secretary edits `config.json` and the templates. The volunteer who runs the server restarts it and copies `DATA_DIR` every night.
- Unknown extra fields in any request are ignored, never stored and never returned.
- Only the fields named in this record are built.

## Responses and errors
- Every refused call has a 4xx status and the body `{"message": "<full plain sentence>"}`. There are no other fields. The sentence is everyday words with no field or code names (no `guest_name`, no `starts_at`). The same wording is used whenever the same thing goes wrong.
- 400: bad or malformed input, including invalid JSON or a field of the wrong kind.
- 401: missing, unknown, expired or logged-out session, with a message asking the person to log in again.
- 403: not allowed.
- 404: trip or member does not exist.
- 409: conflict with the current state.
- 413: body over 64 KB.
- A member using an organiser-only action gets 403 "Only organisers can do this."
- Length caps; longer is refused with 400:

| Field | Limit |
|---|---|
| trip title | 200 characters |
| meeting point | 200 characters |
| member name | 100 characters |
| guest name | 100 characters |
| cancellation reason | 500 characters |

- Line breaks are removed from anything placed in an email subject or header.
- Fixed wording, all 409 unless noted:

| Situation | Message |
|---|---|
| Duplicate `POST /members` | "A member with that email address already exists." |
| Dropping out after the start | "This trip has already started, so you cannot drop out." |
| Signing up for a cancelled trip | "This trip has been cancelled, so you cannot sign up." |
| Signing up after the start | a plain sentence that the trip has started |
| Adding a guest to a full trip | "The trip is full, so a guest cannot be added." |
| Late `accept` | "Sorry, that place has already been taken." |
| `accept` with nothing on offer | "There is no place on offer for you on this trip." |
| Member sends `member_id` (403) | "Only organisers can sign other people up." |
| Bad, unknown or expired login link, or link of a switched-off member (401) | "This link has expired or is not valid. Please ask for a new one." |

## Login, sessions, logout
- `POST /login/request` with `{"email": ...}`. Anything that is not an email address (missing or malformed) is refused with 400 and a plain message.
- Any well-formed address, whether member, unknown or switched off, gets the same 200 and body `{"message": "If that address belongs to a member, a login link has been sent."}`. Unknown addresses send nothing and create nothing.
- The limit is 3 requests per email address in the previous 60 minutes, comparing addresses ignoring case and spaces. Requests for non-members count too. The fourth gets the same reply and no mail. There is no rate limit by source address.
- The login email (kind `login`) contains `https://club.example/login?token=<token>`. The host is fixed in code for now.
- A login link works for 7 days and can be used more than once. A new request does not cancel earlier links; each works for its own 7 days. Lifetimes are fixed, not settings.
- `POST /login` with `{"token": ...}` returns a session. A bad, unknown, expired or switched-off-member token gets 401 with the link message above.
- A session lasts 90 days and is sent as `Authorization: Bearer <session>`.
- `POST /logout` is for any logged-in person, takes `{}`, ends the calling session at once, and replies 200 `{}`.

## Members
- A member has `id`, `email` (lower-cased and trimmed), `name`, `phone`, `organiser` and `active` (false when switched off). Email addresses are compared ignoring case and spaces, and each member has their own.
- `POST /members` (organiser-only) takes `email`, `name`, `phone` and `organiser`, and replies 201 `{"id": ...}`. An empty name, an empty email or an email that is not an address is refused with 400. A duplicate is refused with 409. The new member is emailed a `welcome` mail containing their first login link.
- `GET /members` (organiser-only) replies 200 `{"members": [<member>, ...]}`.
- `GET /members/{id}` (organiser-only) replies the member.
- `PATCH /members/{id}` (organiser-only) accepts `email`, `name` and `phone`, and replies 200 with the member. Only organisers change member details.
- `GET /me` (any logged-in person) replies 200 with `id`, `email`, `name`, `phone` and `organiser`.
- `DELETE /members/{id}` (organiser-only) switches the member off. It is not a deletion and nothing is erased.
  - It replies 200 `{}`, and switching off someone already off is a harmless 200.
  - Their sessions and login links stop working at once, and they cannot log in.
  - Their places on future trips, going and waiting, including any guest's, are freed and passed on by the normal rules.
  - Past trip lists still show them, and they get no email.
  - An organiser may switch off themselves while another active organiser remains.
- A member who is switched off gets the same reply as an unknown address when asking for a link.
- Any organiser can do anything on any trip. An organiser can sign up for trips like any member.
- Data requests (access, erasure) are handled by an organiser by hand. Nothing is erased or anonymised.

## Trips
- A trip has `id`, `title`, `starts_at`, `places`, `places_taken`, `meeting_point`, `cancelled`, `me`, and `contacts` (organisers only).
- `places_taken` counts every person with a place, guests included. It can exceed `places` after a trip is made smaller.
- `contacts` is a list of member ids. It starts as the organiser who made the trip if left out, and organisers can change it on create and PATCH.
- `starts_at` is accepted only with a time zone or Z; one without is refused. It must be in the future, and exactly now counts as past. It is returned in club time with its offset (for example 09:00 means 09:00). Every time shown is club time.
- `places` must be a whole number of at least 1, with no maximum.
- `POST /trips` (organiser-only) requires `title`, `starts_at`, `places` and `meeting_point`, and optionally takes `contacts`. It replies 201 `{"id": ...}`.
- `PATCH /trips/{id}` (organiser-only) accepts `title`, `starts_at`, `places`, `meeting_point` and `contacts`, and replies 200 with the whole trip as the organiser sees it. A past start or fewer than 1 place is refused as at creation. Editing a cancelled trip or one that has started is refused with 409.
- `POST /trips/{id}/cancel` (organiser-only) takes `{}` or `{"reason": "..."}` and replies 200 `{}`.
  - The trip stays in the list with `cancelled: true` and takes no more sign-ups.
  - Everyone going or waiting gets a `cancelled` email, which includes the reason if one was given. Reminders for the trip stop.
  - Cancelling an already-cancelled trip is a harmless 200 with no second email.
- `GET /trips` lists trips soonest first, with no pagination.
  - Each trip carries the base fields, `meeting_point`, `cancelled` and `me`. It has no `going` or `waiting` lists.
  - Past trips are left out unless `include_past=true`. Cancelled trips stay in the list.
  - `from` and `to` (YYYY-MM-DD) are whole days in club time with both ends included. A bad date is refused with 400.
- `GET /trips/{id}` is the same plus the lists below.
  - A member with a place gets `going` as `[{"name": "Mary O."}]` (no ids) and `places_taken`. A name is shown as the first word plus the initial of the last word, and a one-word name is shown whole.
  - A member without a place has no `going` and no `waiting` key, only `places_taken`. No member ever sees the waiting list.
  - Organisers get `going` entries `{"member_id", "name", "phone"}`, with `guest_name` added when that member has a guest, and `waiting` entries `{"member_id", "name", "phone"}`, with full names.
  - An organiser who is going has the same `me` as anyone and also sees the full lists.
- `me` on a trip is `{"status": "going" | "waiting" | "offered" | "none"}`, plus `position` when waiting (counting from 1, updating as people ahead leave) and `guest_name` when they have a guest. Someone who dropped out, or was never on the trip, shows "none". "Offered" is shown while a late offer is open to them.

## Sign-up, drop-out, waiting list
- `POST /trips/{id}/signup` takes `{}` for yourself. It may carry `guest_name`, and an organiser may add `member_id`. The reply is 200 `{"status": "going"}` or `{"status": "waiting", "position": N}`.
- If the trip is full, or the number going is at or above the places, the member joins the back of the waiting list and gets `waiting` with their position.
- Repeating a sign-up is an idempotent 200 returning the current state, including waiting and position. No second place is taken.
- Signing up after the start is refused, and signing up for a cancelled trip is refused.
- A member who dropped out can sign up again. If they join the waiting list they go to the back.
- The waiting list is strictly first come, first served, with no priority members, no per-member limits and no cap.
- `POST /trips/{id}/dropout` takes `{}`, `{"guest_only": true}` or, for organisers, `{"member_id": ...}`. It replies 200 `{"status": "none"}`, or `{"status": "going"}` after `guest_only`.
  - Dropping out when not signed up is an idempotent 200 `{"status": "none"}`.
  - Dropping out after the start is refused, and the person stays listed as going. There is no cutoff before the start.
  - Dropping out of a cancelled trip is a harmless 200 that changes nothing.
- Guests: one guest per trip (`guest_limit`), given as `guest_name` in the same booking as the member.
  - The guest takes a place of their own, so a member with a guest counts 2 in `places_taken`.
  - A sign-up with a guest needs 2 places. If fewer than 2 are free, the member and guest wait together as one entry.
  - Only the member is emailed, and only organisers see the guest (`guest_name` on the member's `going` entry). A member sees their own guest in `me`.
  - If the member is already going, a second `POST /trips/{id}/signup` with `guest_name` adds the guest if a place is free. Otherwise it is refused with 409 and the full-trip message, because a guest never waits alone. A guest never waits alone.
  - A member takes the guest off with `{"guest_only": true}`; their own place stays and the freed place is passed on.
  - A member may send `guest_name` for their own guest. A member sending `member_id` is refused.
- Organisers acting for members: an organiser's sign-up or drop-out with `member_id` acts for that member, who is emailed (`placed_by_organiser` or `removed_by_organiser`) saying which organiser did it. Without `member_id` it acts for the organiser themselves. An unknown member (404) or a switched-off member is refused.
- When a place opens outside the last 24 hours (a drop-out, guest removal, switch-off, or more places), the first waiting person who fits it gets it automatically and is emailed (`moved_up`). No confirming and no organiser approval.
  - That email names the trip, gives its date and says how to drop out.
  - When one place is free and a pair (member plus guest) is first in line, the first single waiting behind them takes the place, and the pair keeps its position first.
  - Everyone behind moves up by the same rules. Increasing a trip's places promotes waiting people in order, each emailed.
- Reducing places below the number going does not refuse, remove or move anyone. The trip stays over-full and takes no more sign-ups. Anyone new waits, with positions counting from 1. A drop-out moves nobody up until the number going is below the new number of places. The organiser sorts it out.

## Late offers (last 24 hours, `late_window_hours`)
- In the last 24 hours before the start, a place that opens is not given automatically. Everyone waiting who fits the free place is emailed an `offer`, and the first to accept gets it. The offer stays open until the trip starts. A waiting pair is not offered a single place.
- When the clock reaches 24 hours before the start and places are already free with people waiting, everyone eligible is emailed the offer at that moment.
- A new sign-up in that window joins the back of the waiting list and is sent the offer too. It can then accept like anyone else waiting.
- `POST /trips/{id}/accept` takes `{}` and replies 200 `{"status": "going"}`. It is for members, and for organisers acting for themselves.
  - Someone already going gets 200 going, so the winner repeating the accept succeeds.
  - A later accepter gets 409 with the place-taken message.
  - Someone with nothing on offer (not waiting, trip not in its last 24 hours, or no free place) gets 409 with the no-place-on-offer message.
- Everyone else who was offered is emailed `offer_taken` once the place is taken.
- If an organiser moves the start so the trip is no longer inside 24 hours, open offers end and any free place goes to the first waiting person by the normal rules.
- If an offered place is still empty `empty_place_alert_hours` (6) before the start, the trip's `contacts` are emailed an `empty_place` alert. If the trip has no contacts left (switched-off ones are dropped), it goes to `club_contact`. The alert is sent once per trip and not again if the place is later filled and freed.

## Reminders
- There is one reminder per trip, for every trip by the same rule. It is due `reminder_days` (2) days before the trip's day in club time, at `reminder_hour` (09:00) club time.
- It goes only to people with a place (going, not waiting), says how to drop out, and states the meeting point and start time.
- Each person gets it exactly once per trip, however the clock jumps or the server restarts. It is never sent twice and never missed.
- If the reminder time has already passed when someone gets a place (sign-up, moved up, accepting an offer), or when a trip is created, it goes at once, once.
- If a trip is rescheduled before the reminder has gone, the reminder follows the new start time. If it has already gone, nobody is reminded again.
- Started or cancelled trips get no reminder.

## Change emails
- When title, start time or meeting point change, everyone going or waiting gets one `changed` email listing all of the changes in that edit. A change to `places` alone sends none, though anyone who moves up gets their `moved_up` email.
- A person who signs up or joins the waiting list gets a `signup` or `waiting` email, with their position if waiting. There is no email when a waiting position changes.
- Organisers are not emailed about sign-ups or drop-outs. Nobody other than the member concerned gets these emails, except the empty-place alert to contacts.

## Mail
- `MAIL_SENDER` is an environment variable naming an importable module with `send(message)`. The default is `outbox_sender`, a module in the repository root that writes one JSON file per email in `DATA_DIR/outbox/`.
- Every mail has `to`, `subject`, `body`, `kind`, `sent_at` (ISO 8601 UTC, for example 2027-05-01T08:00:00Z) and `reply_to`, a list of addresses. For trip mail `reply_to` is the trip's contacts, or `club_contact` if none are left. For other mail it is `club_contact`.
- The kinds are login, welcome, reminder, signup, waiting, moved_up, offer, offer_taken, cancelled, changed, placed_by_organiser, removed_by_organiser and empty_place. The kinds may grow.
- Each kind has a template file `templates/<kind>.txt` beside `server.py`, not under `DATA_DIR`. They are read at start. A missing file stops the server with a plain line naming it.
- Template layout: the first line is `Subject: <text>`, then a blank line, then the body. Blanks are `{name}`-style: {name}, {trip_title}, {start}, {meeting_point}, {position}, {reason}, {changes}, {organiser}, {login_link}, {club_name} and {public_url}. Times in {start} are club time.
- If sending fails, the action still succeeds. The failed mail is stored in `DATA_DIR/failures/` with its error, and there is no automatic retry.
- `GET /mail/failures` (organiser-only) replies 200 `{"failures": [{"to", "kind", "subject", "body", "error", "failed_at"}]}`. For kinds `login` and `welcome`, `body` is left out so the link is not shown.

## Export, import, log
- `GET /export` (organiser-only) replies 200 `{"version": 1, "members": [...], "trips": [...], "mail": [...], "failures": [...], "log": [...]}`. Everything comes out whole. It contains no sessions or login tokens, and login and welcome mail bodies are left out.
- `IMPORT_FILE` names an export file. A new server starts from it, but only when `DATA_DIR` holds no data yet; otherwise it is ignored. Everyone must log in again after an import.
- `GET /log` (organiser-only) lists what organisers did for members (sign-ups, drop-outs, member changes, switch-offs), with who, what and when. The log is part of the export.

# Parked for later
- Per-member reminder settings (`reminder_days` 1 to 14, reminders on/off) and `PATCH /me`.
- Membership expiry (`membership_expires`), the expired-member sign-up block, and its message in `me` and refusals.
- Read-only committee role (`committee` flag, full names without phones, granting and revoking it).
- A member's `show_name` choice and the "Another member" display.
- Last login shown to organisers (`last_login`, "never").
- Weekly repeating trips (`repeat_weekly`, `ids` in the reply).
- Copying an earlier trip (`POST /trips/{id}/copy`).
- A guest's own email address (`guest_email`) and the guest's reminder.
- Calendar files (`ics`, UID, SEQUENCE, three-hour length) on trip emails.
- Delivered/opened tracking per email and the mail list on `GET /members/{id}`.
- Per-member "do not offer me a place less than N days before" (`no_offer_days`) and skipping such members for offers.
- Text message (`sms` kind and template) for late offers.
- Trip `difficulty` grade and the `grade` filter on the trip list.
- Adding members from a CSV file (`POST /members/import`), including the welcome email for each member added that way.
- Printable going list as CSV (`GET /trips/{id}/going.csv`).
- Marking who turned up and the per-member count of no-shows.
- Filtering `GET /log` by member and date, and keeping the log for two years.
- `PUBLIC_URL` and `ALLOWED_ORIGINS` settings and CORS handling (values to come from the front-end developer).
- Demoting organisers, changing the `organiser` flag through `PATCH /members/{id}`, switching a member back on (`POST /members/{id}/activate`), and protecting the last active organiser from removal or demotion.