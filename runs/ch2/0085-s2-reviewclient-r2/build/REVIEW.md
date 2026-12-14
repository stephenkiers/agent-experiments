# Review of the build

## How the code is written

1. club/config.py `Config.load` and `_valid`, club/mail.py `render`, club/clock.py `Clock.now`: failures are swallowed and replaced with fallbacks (standard 4). An unreadable config file silently returns the old settings, bad values are only logged, a missing template sends generic text, and an unparseable now.txt reuses the last time. `_valid` also uses a bare `except Exception`. Raise typed errors that name the file and field, catch only specific exceptions (e.g. `ZoneInfoNotFoundError`, `ValueError`), and allow any deliberate fallback only as a narrow, documented case.
2. club/config.py `Config.__init__`, club/http.py `main`, club/members.py `ensure_first_organiser`: startup input is not validated (standard 3). The config file is not read or checked until first use. String fields such as `site_url` and `club_contact` get only a type check. `PORT` has no range check, an empty `DATA_DIR` is accepted, and `ORGANISER_EMAIL` skips the email check in `fields.email`. Validate every config field and environment variable for type, format and length at startup, and refuse to start with a clear message. Also replace the `exists` then `open("w")` default-file write with exclusive create (`"x"`).
3. Repository root (no file or function): there is no single command running lint, type check and tests (standard 1). The only instruction is the unittest line in the tests/test_service.py docstring. Add one `check` script with lint and type-checker configuration, declare those tool versions, and make it pass. It will need to catch things like the lambda assigned to `fill` in club/mail.py `render`.
4. All of club/, e.g. club/context.py `Club`, `get_member`, `get_trip`, club/config.py `Config.load`, club/app.py `Request`: there are no type annotations, and members, trips, bookings, settings, mail messages and request bodies travel as `sqlite3.Row` or loose dicts (standard 2). Add typed models (dataclasses or TypedDicts) such as `Member`, `Trip`, `Booking`, `Settings` and `OutgoingMail`, convert at the storage and request boundaries, and annotate every signature.
5. club/bookings.py `signup`, `fill`, `_set_status`; club/mail.py `_send_one`, `_record_failure`, `_still_wanted`; club/app.py `route`; club/context.py `Club.record`, `trip_mail`: fixed sets of values are bare strings (standard 2). This covers booking status, mail status, mail kind, log action and route role. In `signup`, `kind` and `action` are also reassigned strings that drive control flow. Define enums (`BookingStatus`, `MailStatus`, `MailKind`, `LogAction`, `Role`) and use them everywhere, including as SQL parameters in place of inline literals.
6. club/bookings.py `signup`, club/trips.py `update` and `view`: these functions are long and do several jobs each. `signup` parses input, checks permission, handles both amending and creating a booking, logs and sends mail. Split it into named steps such as `_amend_booking`, `_create_booking` and `_announce_signup`. Split `update` into collect changes, apply, and notify. Split `view` into separate organiser and member detail builders.
7. club/bookings.py, club/trips.py, club/members.py, club/reminders.py, club/mail.py `_still_wanted`, club/app.py `history` and `list_members`: business rules are interleaved with raw SQL, and the router runs queries and assembles the log itself despite its module docstring (standard 11). Move queries into repository functions per record type, keep the rules working on typed objects, and move the history and member listing out of app.py.
8. club/trips.py `create`/`update`, club/members.py `add`/`update`, club/auth.py `authenticate`/`log_out`, club/reminders.py `queue_due`: logic is duplicated. Field rules and limits for title, description, name and phone are written twice. The column-by-column UPDATE loop appears in both `update` functions. Bearer token parsing is repeated. `queue_due` words its own guest note alongside `bookings._guest_note`. Give each a single helper, such as `_title(body)`, `_name(body)` and `_bearer_token(header)`.
9. club/trips.py `_starts_at`, `_places`, `create`, `cancel`; club/members.py `add`; club/bookings.py `signup`; club/fields.py `email`; club/context.py `get_member`, `get_trip`; club/config.py `_valid`; club/auth.py `request_link`, `log_in`; club/reminders.py `due_at`: values are unnamed (100, 50, 5000, 1000, 320, 10_000, 2000, 9000, `2**62`, 100_000, 23, token size 32, one-hour windows). Make them named constants such as `MAX_NAME_LENGTH`, `MAX_DESCRIPTION_LENGTH`, `MAX_ID` and `LOGIN_LIMIT_WINDOW`.
10. All public functions, e.g. club/bookings.py `signup`, `dropout`, `accept`, `fill`; club/trips.py `update`, `cancel`; club/auth.py `authenticate`; club/mail.py `Mailer.queue`, `flush`: docstrings are missing or do not state preconditions and failures (standard 5). For each, document what must already be true (e.g. inside a transaction) and every `Refused`, database and file error it can raise.
11. club/app.py `history`, `list_members`; club/trips.py `list_all`; club/mail.py `Mailer.failures`, `flush`; club/http.py `main`: collections and concurrency have no limits (standard 9). Lists and the due-mail query load every row, the log and mail tables grow forever, `contacts` lists are not length-checked, and `ThreadingHTTPServer` starts unlimited threads. Add explicit named limits, paging or batching, a retention rule and a bounded worker count.
12. club/app.py `App.handle`, club/http.py `Handler._serve` and `run_timer`, club/mail.py `_send_one`: errors cannot be traced to a request, and catch-all handlers log and carry on (standards 4 and 15). The post-request `except Exception` in `handle` records neither method nor path. Assign a request id and include it in every log line and error reply. Catch the specific expected errors (`sqlite3.Error`, `OSError`, a declared sender error) and keep one documented top-level handler for the rest.
13. club/bookings.py `listed`, `fill`, `party`, `_who`; club/trips.py `_booked`; club/app.py route functions: names are unclear or mix terms. `listed` sits beside the unrelated member flag `unlisted`, `_booked` includes people only waiting, booking and sign-up name one concept, and `r`, `b`, `d`, `e` carry real meaning. Rename, for example to `bookings_with_status`, `hand_out_free_places`, `party_size`, `_target_member`, `_going_or_waiting` and `request`.
14. club/context.py `get_member`, club/db.py `Database.close`, club/http.py `main`: no caller ever passes `active_only`, and `close` is called only by tests (standard 12). The server's shutdown path never closes the database or waits for the timer thread (standard 10). Remove the unused parameter, add `App.close()` that joins the timer and closes the database, and call it from `main`'s `finally`.
15. tests/test_service.py `test_link_is_reusable_for_seven_days` and `test_reminder_is_sent_once_at_nine_club_time`: the first would still pass if links expired after a few hours, because it never reuses the link just before day seven (standard 14). Add that assertion. The second creates a second `App` to mimic a restart and never closes its database; close it.

## What it does in cases nobody asked about

**1.** An email is stuck because the mail service is down (say "you've got a place" or "new time: 10:00"). Before it goes, the trip is cancelled, the member drops out, or the time changes again.

It does this today: Only reminders and late free-place emails are re-checked before sending. Other trip emails are retried for up to 48 hours exactly as first written. A member can get "cancelled" and then, later, "you have a place", or receive an old start time after the new one.

**Client:** Don't mind.

**2.** A member on a full trip with a waiting list mistyped their guest's name, or wants to bring a different person instead.

It does this today: Sending the new name is refused because it counts as a second guest. The only way is to remove the guest and add again. Removing the guest immediately gives that place to someone waiting (or offers it out in the last 24 hours), so the member cannot get it back.

**Client:** Don't mind.

**3.** The mail service is slow or hanging when a member signs up, or when an organiser cancels a trip with dozens of people on it.

It does this today: Each change request sends all due mail itself, one email at a time, before replying. The screen can sit waiting or time out although the change is already saved, and other requests and reminders queue behind the same sending lock.

**Client:** Don't mind.

**4.** Someone drops out the evening before a trip whose only contact organiser has since left the club or stopped being an organiser.

It does this today: The short-notice alert goes only to the trip's contacts. With none left, nobody is told, so nobody phones the waiting members who don't read email.

**Client:** Don't mind.

**5.** A member removes their guest, from a booking that has a place or one that is waiting, and gets the confirmation email.

It does this today: The email is built from the booking as it was before the change, so it is handed the line "Your booking includes your guest: Pat." If the guest-removed wording shows that line, it says the opposite of what happened.

**Client:** Don't mind.

**6.** ORGANISER_EMAIL is mistyped on the very first start.

It does this today: The mistyped address is saved unchecked as the only organiser. Correcting the setting and restarting does nothing because a member already exists, so nobody can log in without editing or deleting the database.

**Client:** Don't mind.

**7.** The first start is attempted without ORGANISER_EMAIL, then repeated with it set.

It does this today: The failed start has already written config.json with an empty club contact. The second start keeps the empty value, so emails for a trip with no contacts have no reply address at all.

**Client:** No. Every mail must carry a `reply_to`, because a person has to get the replies. It goes to the trip's contacts, or to the `club_contact` if none are left, never to nobody.

**8.** The first organiser leaves the club and is removed.

It does this today: Their personal address was copied into config.json as the club contact at first start. Replies for trips with no contacts still go to them.

**Client:** Right.

**9.** The mail service is down for more than two days, for example over a long weekend when reminders are due.

It does this today: After 48 hours each email is marked as given up and never retried, even if the trip has not started. A reminder also counts as done, so it is never recreated. Nobody is told unless an organiser happens to open the failures list, and there is no way to resend.

**Client:** Don't mind.

**10.** An organiser notices a member's email address is wrong and corrects it while emails to that member are still waiting to be sent.

It does this today: Old login links are cancelled, but queued emails keep the old address and go on being retried to it, possibly reaching a stranger.

**Client:** Don't mind.

**11.** In the last 24 hours one place is free and a member waiting with a guest removes the guest so that they fit.

It does this today: The guest is removed, but the member is neither moved up nor told they can now accept, because no place was newly freed. The seat can stay empty.

**Client:** Don't mind.

**12.** An organiser removes a member from the club the day before a trip they were going on.

It does this today: The place is offered to the waiting list, but the trip's contacts get no short-notice alert, unlike an ordinary late drop-out. The organiser removing them may not be the one running the trip.

**Client:** Don't mind.

**13.** The committee changes a number in config.json and someone types it wrongly, for example "48" in quotes for the late window.

It does this today: The bad value is replaced by the built-in default, not the previous setting. A broken file read after a restart means all defaults. The only sign is a line in the server's log, so reminders or the late window can quietly run on the wrong rule.

**Client:** No. A bad `config.json` should stop the server from starting. It should print one plain line saying what's wrong and exit with a non-zero status, and never quietly fall back to defaults.

