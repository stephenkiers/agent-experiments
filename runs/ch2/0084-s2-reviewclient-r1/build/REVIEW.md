# Review of the build

## How the code is written

1. club/config.py, `Config.load`: an unreadable file, bad JSON, an out-of-range number, a wrong type or an unknown timezone is logged and replaced by a default, and unknown keys are accepted. This breaks standards 3 and 4. Parse into a typed `Settings` model that validates every field (including `club_contact`, `login_url` and `timezone`), rejects unknown keys and raises a specific error. Load it once in `App.__init__` so a bad file stops startup, and refuse work if a later re-read fails.
2. club/times.py `Clock.now`, and club/bookings.py `tell`: failures are hidden. `now` returns the last value or real time when `now.txt` is unreadable or malformed. `tell` silently returns when the member is not found. Raise a specific error in both. If a half-written clock file must be tolerated, retry a bounded number of times and then fail. If skipping inactive members is intended, make the caller decide that explicitly.
3. club/web.py `Worker.run` and `Worker.flush`, and club/mail.py `_deliver`: `except Exception` logs and carries on, and `flush` ignores whether `wait_for` timed out. In one pass, a failure in `do_timed_work` also skips mail delivery. Define a `MailSendError` that senders must raise and catch only the expected types. Handle timed work and delivery separately, record or surface repeated worker failure (for example through `/health`), and handle the timeout result explicitly.
4. Repository root: there is no single check command and no lint or type-check configuration; the only instruction is the `unittest` line in the tests/test_service.py docstring. Add one command (for example `check.sh` or a Makefile target) that runs lint, a strict type check and all tests from a clean checkout.
5. All of club/, notably app.py `Unit`, bookings.py `bookings`/`sign_up`/`status_of`, mail.py `queue` and web.py `Request`: there are no type annotations, and records travel as `sqlite3.Row` and loose dicts. Booking status, mail state, mail kind, log action and route `who` are bare strings. Add annotations, dataclasses for Member, Trip, Booking, Settings and the mail message, and enums for those fixed sets.
6. club/web.py `main`, `dispatch`, `read_body` and `history`, and club/mail.py `make_sender`: boundary input is not fully checked. `PORT` goes straight to `int()`, and `DATA_DIR` gets only a presence check. `dispatch` truncates path ids with `g[:18]`, so a long id silently becomes a different one. `history` ignores a non-numeric filter (returning the whole log) and also truncates. Validate environment variables, ids and query values for type, range and length in validate.py, and refuse bad ones.
7. club/bookings.py `sign_up` and `drop_out`, club/trips.py `update`, club/web.py `dispatch`: these functions are long and do several jobs behind interacting flags (`adding`, `move`, `late`, `reserved`, `guest_only`). Split them, for example into `_create_booking`, `_add_guest`, `_remove_guest`, `_cancel_booking`, `_apply_trip_changes`, `_notify_trip_changed`, `_match_route` and `_authorise`. Keep the decision rules in pure functions that can be tested directly.
8. club/bookings.py, club/trips.py, club/members.py and club/web.py `history`: business rules are interleaved with raw SQL and row indexing, and `history` queries, joins and formats inside the HTTP handler. It also assembles its WHERE clause by joining strings. Move queries into a storage module with named methods, including a fixed parameterised log query, and keep rules and transport separate from it.
9. club/bookings.py `sign_up`/`drop_out`/`release_all`, club/trips.py `update`/`cancel`/`create`/`view`, club/members.py `add`/`update`: there is repeated logic. Extract helpers for: choosing the `signed_up` or `waiting` mail kind (also use an enum); deleting a booking; telling everyone going and waiting; querying a trip's active organiser contacts (also in `reply_addresses`); and validating title, description, name and phone, which repeats the limits in create and update.
10. club/validate.py (`text`, `email`, `whole`, `future_time`), club/trips.py, club/members.py `get`/`add`/`update`, club/auth.py `request_link`/`log_in`, club/mail.py `_deliver`, club/web.py `dispatch`/`Handler`: values are unnamed, including 100, 40, 2000, 1000, 254, 10_000, 2200, `2**62`, 18, the -1 hour window, token sizes 24 and 32, the 500-character error cut and the 30-second timeout. Give each a named constant, defined once per concept.
11. club/members.py `listing`, club/trips.py `listing`, club/mail.py `failures` and `deliver_due`, club/web.py `history` and `main`: results, the mail and log tables, and `ThreadingHTTPServer` request threads have no explicit limit. Add page sizes or LIMITs, a batch size for due mail, a retention or size bound for stored mail, and a cap on concurrent request threads.
12. club/app.py `App.__init__`, club/web.py `main`, club/config.py `write_defaults_if_missing`, club/mail.py `OutboxSender.send`: the database connection and server are never closed, a failed send can leave a `.partial` file, and the defaults file is written non-atomically after a check-then-act `os.path.exists`. Close the server and connection in `finally` or context managers (handling SIGTERM too), remove the partial file on error, and write the config with exclusive creation or temp-file-and-replace.
13. All public functions (for example bookings.py `sign_up`/`accept`/`drop_out`, auth.py `request_link`/`log_in`, mail.py `queue`/`render`/`deliver_due`, members.py and trips.py): docstrings are missing or one line, with no preconditions or failure modes. Document what each requires and every way it can fail, including `Refused`, database, file and sender errors.
14. club/web.py `handle_request` and `log_message`, and club/mail.py `_deliver`: log lines cannot be traced to a request, refusals carry no context, and raw sender exception text is logged and returned by `/mail/failures`, where it could contain credentials. Give each request an id that appears in its logs and error reply, store it with queued mail, and record a sanitised error category instead of `str(exc)`.
15. club/app.py `Unit.later`, club/members.py `get`, club/web.py handlers: `later()` with no arguments is used to mean "now as stored text", `get`'s `active` parameter is never passed by any caller, and `r`, `m`, `k` and `out` hide what they hold. Add `now_iso()`, remove the unused parameter, and use domain names such as `request`, `member` and `trip_view`.

## What it does in cases nobody asked about

**1.** The mail service is struggling. Ann's "you have a place" email or a reminder is still waiting to be retried when Ann drops out, or the trip is cancelled or moved.

It does this today: Queued mail is never withdrawn or rechecked. The old message is retried on its own schedule and can arrive after the newer "dropped out", "cancelled" or "new time" email. Ann may be left believing the trip is on, or that they still have a place, and a reminder can show the old time.

**Client:** Don't mind.

**2.** The first organiser's email address is later changed in the member list (new job, or they hand the address to someone else), and the server is restarted with the same ORGANISER_EMAIL setting.

It does this today: Startup finds no member with the old address, so it creates a new active organiser for it, even though the club already has organisers. Whoever reads that mailbox can request a login link and see every name and phone number.

**Client:** Don't mind.

**3.** A place frees up in the last 24 hours and the waiting list is emailed. Before any of them looks, a member who wasn't on the list tries to sign up.

It does this today: They are put on the list, immediately emailed the same offer, and can call accept straight away. The newcomer takes the place in two taps, ahead of everyone who was already waiting.

**Client:** Don't mind.

**4.** The organiser moves the meeting point by editing the trip description a few days before, or after the reminder has gone.

It does this today: Nobody is emailed, because only title and start time changes send mail. People who already had the reminder keep the old meeting place.

**Client:** Don't mind.

**5.** An organiser notices Bob's email address was mistyped and corrects it after Bob's place email or reminder has failed or while it is still retrying.

It does this today: The unsent mail stays addressed to the wrong address. The reminder is already marked as done, so Bob never gets it at the corrected one.

**Client:** Don't mind.

**6.** The mail service is down for more than two days, starting when reminders are due, but it comes back before the trip.

It does this today: The reminder is given up after 48 hours and marked failed. It is already recorded as sent, so it is never tried again, although the trip hasn't started.

**Client:** Don't mind.

**7.** The first organiser leaves the club and is removed. Later a trip has no contacts left and someone drops out the day before.

It does this today: club_contact was filled in with that person's address at first start and is not updated. Replies, and the late drop-out notice with the member's name and phone number, go to someone who is no longer in the club.

**Client:** Don't mind.

**8.** After a committee meeting someone edits config.json, say to make the late window 48 hours, and leaves a stray comma.

It does this today: The whole file is ignored and every setting silently reverts to its default, including late window, guests, reminder timing and time zone. Places can be handed out and emails sent under rules the club didn't choose, with only a line in the server log.

**Client:** No. If `config.json` is broken, the server should refuse to start. It should print one plain line saying what's wrong and exit with a non-zero status, never quietly fall back to the defaults.

**9.** The future real mail service stops responding partway through a send instead of returning an error.

It does this today: The single background thread waits on it indefinitely. All later emails, login links and timed reminders stop until someone restarts the server.

**Client:** Don't mind.

**10.** The secretary rewords an email and saves it without the "Subject:" line, or in an encoding that garbles the £ sign.

It does this today: Every email of that kind fails, including login links if that is the file. After 48 hours they are abandoned for good, and organisers only find out if they check the failures list.

**Client:** Don't mind.

**11.** A member who is going with a guest wants to bring a different person instead, on a trip with a waiting list.

It does this today: Adding the new name is refused because the limit is one. Removing the old guest first hands the place to the waiting list at once, so the replacement can't come.

**Client:** Don't mind.

**12.** An organiser enters the wrong date after reminders have gone out, a new reminder goes for the wrong date, and they then put the original date back.

It does this today: Members get a change email, but no fresh reminder for the restored date because one was recorded earlier. The latest reminder in their inbox shows the wrong date.

**Client:** Don't mind.

**13.** An organiser on a poor signal presses "create trip" twice.

It does this today: Two identical trips are created, and members can split between them or hold places on both.

**Client:** Don't mind.

**14.** The committee sets the reminder to go on the morning of the trip (reminder_days 0, 9 o'clock), and a walk starts at 8.

It does this today: The reminder time falls after the start, so nobody on that trip gets a reminder.

**Client:** Don't mind.

