# Review of the build

## How the code is written

1. **Errors swallowed in configuration** (`club/config.py`: `load`, `_valid`; `club/app.py`: `build`, `main`). An unreadable file or bad value is logged once and replaced by the default, and an unusable `MAIL_SENDER` is logged while start-up carries on. `club_contact`, `site_url` and `mail_sender` get only a type check. `ORGANISER_EMAIL` is never format-checked, and `PORT` is only `isdigit()`, with no range check. Validate every setting and environment variable at startup and refuse to start on failure. For a bad edit made while running, fail explicitly instead of silently using defaults.
2. **Failures replaced by fallbacks** (`club/templates.py`: `render`; `club/clock.py`: `Clock.now`). A missing template produces a made-up email that dumps the raw values. An unreadable or malformed `now.txt` falls back to the last good time or the system time. Raise a specific error in both places and let the caller refuse or retry. Check at startup that every template exists. In `app.run_timed_work` and `Mailer.run`, narrow the catch-all `except Exception` to the expected failures.
3. **No single check command** (repository root; `tests/test_service.py` docstring). Only a unittest invocation is documented, with no lint or type check. Add one command, such as a `check` script or Makefile target, that runs lint, a strict type check and all tests.
4. **Untyped code and loose records** (all modules, notably `club/context.py`: `Work`; `club/api.py`: `Request`). There are no type annotations, `Request.member` is `object`, and members, trips and bookings travel as `sqlite3.Row` or ad hoc dicts indexed by string. Add typed `Member`, `Trip` and `Booking` models and annotate every signature. Do the row mapping in a storage layer, so that the rules in `bookings.py`, `trips.py` and `members.py` are no longer interleaved with SQL.
5. **Fixed sets written as strings** (`club/bookings.py`, `club/context.py`: `send` and `log`, `club/api.py`: `ROUTES`). Booking status (`going`, `waiting`), mail kind, log action and access level (`ANYONE`, `MEMBER`, `ORGANISER`) are bare strings. Make each an `Enum` and use it in signatures and comparisons.
6. **Long, many-purpose function** (`club/trips.py`: `update`). It validates fields, sets contacts, diffs values, writes SQL, bumps the schedule, withdraws reminders, logs, emails members, settles the waiting list and sends reminders. Split it into parse-changes, apply-changes and notify-and-settle steps. `members.update` needs the same separation of validation from writing.
7. **Duplicated booking logic** (`club/bookings.py`). `drop_out` and `release_all` both delete the booking, withdraw reminders and log a `dropout`. `_new_booking` and `_add_guest` both pick `added_going` or `added_waiting` and send it. `_promote` and `_offer` both run the raw member query. `", ".join(guests(...))` is repeated here and in `trips.detail`. Extract `_remove_booking`, `_tell_added`, a member lookup and `guest_label`.
8. **Login tokens kept in clear, contrary to the docstring** (`club/auth.py`: module docstring and `request_link`; `club/context.py`: `Work.send`). The docstring says only hashes of tokens are stored, but the full login link is saved in `mail.body` and never purged. Clear the body once the mail is sent or abandoned, and make the docstring accurate.
9. **Unbounded growth and retries** (`club/auth.py`: `tidy`; `club/mail.py`: `_deliver`, `deliver_due`; `club/app.py`: `Server`). `tidy` removes old link requests but never expired sessions or login tokens. Mail has no maximum attempt count, only an expiry time. The due-mail query has no `LIMIT`, and the server starts unlimited threads. Give each an explicit, named limit.
10. **Contracts not documented** (public functions such as `bookings.sign_up`, `drop_out`, `accept`, `members.add`, `update`, `remove`, `trips.create`, `update`, `cancel`, `auth.log_in`). Most have no docstring, or one that omits preconditions and failures. State what the caller must guarantee and every way each can fail, including `Refused` statuses, database errors and file errors.
11. **Errors cannot be traced to a request** (`club/api.py`: `_handle`, `log_message`; `club/mail.py`: `_deliver`). A 500 logs only method and path, the reply carries no reference, and mail failures log no traceback. Give each request an ID, include it in log lines and error replies, and record it on queued mail.
12. **Unnamed values** (`club/fields.py`, `club/trips.py`, `club/members.py`, `club/context.py`: `send`, `club/mail.py`, `club/clock.py`: `Clock.now`, `club/api.py`: `_subject`). Field lengths 100, 40, 200, 254 and 500, the 10000-place cap, 3650 days, the `3 * clock.DAY` mail expiry, the `[:300]` error cut, the 5 retries of 0.01 s, the 0.5 s waits and `2 ** 62` are inline literals, some repeated. Make them named constants defined once.
13. **SQL assembled from strings** (`club/members.py`: `update`; `club/trips.py`: `update`; `club/reminders.py`: `withdraw`). f-strings splice column names and a shared `WHERE` fragment into statements, and `withdraw` with its `*args` is hard to read. Write fixed parameterised statements, for example one per updatable column, and two explicit queries in `withdraw`.
14. **Unused parameters** (`club/bookings.py`: `_someone_waiting_fits`, `except_member`; `club/members.py`: `get`, `active_only`). No caller ever passes either one. Remove them and the branches that exist only for them.
15. **Tests that can miss what they name** (`tests/test_service.py`). `test_waiting_list_moves_up_in_order` has only one person waiting, so a wrong queue order would still pass; add a second waiter. The reminder test relies on fixed `time.sleep` calls, so poll with a deadline. Split `test_refusals_cancellation_and_log` so that each test names one behaviour.

## What it does in cases nobody asked about

**1.** An organiser cancels a trip or changes its date while the mail service is down, and it stays down for more than three days (say over a bank holiday), even though the trip is still weeks away.

It does this today: Cancellation and change emails expire 3 days after they are queued. They are then marked as given up and never sent, even after mail starts working again. They appear in /mail/failures, but there is no way to resend them, so members may turn up to a cancelled trip or on the old date.

It should do this: Keep retrying cancellation, time-change and added-to-trip emails at least until the trip's start time, and let an organiser resend failed mail.

**2.** A member with a place on a full trip wants to bring a different guest: Gina instead of Gus.

It does this today: Signing up again with the new name is refused because each member may bring only one guest. The only way round is to remove Gus, which gives that place to the next person waiting, or offers it out in the last 24 hours. Adding Gina is then likely to be refused because the trip is full.

It should do this: Let a member or organiser rename the guest in one step, keeping both places, and record it in the log.

**3.** In the last 24 hours one place frees up, and some or all of the people waiting have booked with a guest.

It does this today: Everyone waiting is emailed that a place is free, including pairs who cannot fit. Their attempt to accept is refused with 'There is not room for both you and your guest'. If only pairs are waiting, the seat stays empty unless one of them works out that they can remove the guest and then accept.

It should do this: Tell pairs plainly that there is only room for one and how to come without the guest, or send them a differently worded email. They should keep their place in the queue either way.

**4.** The first organiser's address is mistyped in ORGANISER_EMAIL at the first start, or the only organiser later changes their own email and gets it wrong.

It does this today: The address is saved without being checked, and no login link ever reaches the organiser. Correcting ORGANISER_EMAIL and restarting does nothing to the member list, because an active organiser already exists. The club is locked out unless someone edits the database.

It should do this: Refuse to start with a malformed ORGANISER_EMAIL, and on start-up make sure the address given there can log in as an organiser. Treat that setting as the recovery route and document it.

**5.** Someone changing the numbers after a committee meeting leaves a stray comma in config.json, after a real mail service has been set up through that file.

It does this today: Every setting silently falls back to its default, with only a line in the server log. The time zone, 24-hour window, guest limit and reminder timing all revert. The mail sender reverts to writing files, so emails are recorded as sent but never reach anyone and do not appear in the failures list.

It should do this: Keep using the last good settings, or at least hold all mail while the file is unreadable. Warn organisers somewhere they will see it.

**6.** Someone drops out, or is removed from the club, in the last 24 hours and the organisers may need to phone round: the trip has no contacts left, nobody is waiting, or the freed place comes from removing a member.

It does this today: No organiser is told. Alerts go only to the trip's contacts, never to the club address. None is sent when the waiting list is empty, or when the place was freed by removing a member.

It should do this: Alert the contacts, or the club contact if there are none, about every late freed place, including when nobody is waiting, since that seat will otherwise stay empty.

**7.** The first organiser has left the club and been removed, club_contact was never filled in, and a member replies to an email about a trip that has no contacts.

It does this today: The reply address falls back to ORGANISER_EMAIL, or to the first active organiser only if that setting is absent. While the old setting remains, members' replies keep going to the person who left.

It should do this: Fall back to a current organiser whenever club_contact is empty and the ORGANISER_EMAIL person is no longer an active organiser.

**8.** A trip is cancelled, or a member drops out, or a late place is taken, while earlier emails about it are still waiting to be delivered because mail was failing.

It does this today: Only unsent reminders are withdrawn. Old 'you've got a place', 'a place is free' and 'the trip has changed' emails can still arrive later, even after the cancellation email, and suggest the trip is on or a place is available.

It should do this: Drop or replace unsent emails that are no longer true when a trip is cancelled or changed, a booking is dropped or a free place is filled.

**9.** A member's email address was mistyped, their trip emails are bouncing, and an organiser corrects it.

It does this today: Queued emails keep the old address. They go on being retried there until they expire, and the member never receives them at the corrected address.

It should do this: When an address is changed, redirect that member's unsent trip emails to the new one. Old login links can stay cancelled.

**10.** The committee shortens late_window_hours, say from 48 to 24, while a trip inside the old window has a free place and people waiting.

It does this today: Nothing happens when the setting changes. The people waiting are not moved up, although automatic promotion now applies, and the seat stays empty until someone accepts or another booking change happens to trigger it.

It should do this: Have the timed check promote waiting people whenever a trip outside the late window has a free place that someone fits.

**11.** After the move to a real mail service, someone types other people's addresses into the login screen and times the replies to find out who is in the club.

It does this today: The server waits up to 1 second for delivery before replying. It pads replies only to 0.15 seconds, so a member's address, which triggers a send, answers noticeably slower than an unknown one.

It should do this: Do not wait for delivery on /login/request. Queue the email and reply after the same fixed delay for everyone.

**12.** An organiser cancels the wrong trip by mistake.

It does this today: There is no way to reopen it: further edits and a second cancel are refused. The organiser has to create a new trip and everyone has to sign up again, losing the waiting-list order, after already being told it was off.

It should do this: Let an organiser reopen a cancelled trip before it starts, keeping the bookings and queue order and emailing everyone on it.

**13.** The first organiser, set up from an address like jane.smith@example.org, goes on a trip before anyone has corrected their name.

It does this today: Their name is taken from the part of the address before the @. Members with a place see 'jane.smith' in the going list instead of 'Jane S.'.

It should do this: Give the first organiser a neutral name such as 'Organiser', or ask for a real name, so that part of their email address is not shown to members.

