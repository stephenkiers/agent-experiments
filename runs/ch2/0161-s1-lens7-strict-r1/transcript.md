# Questions put to the client, and the client's answers

**Q1.** When someone drops out of a full trip, should the first person on the waiting list automatically get the place (and an email), or should an organiser confirm it, or should they be offered the place and have to accept it within a time limit?

**A.** The first person waiting gets the place automatically and is emailed. It's fair, and it's no work for the organiser.

**Q2.** If an organiser raises a trip's places, should waiting people be promoted automatically in order and emailed?

**A.** Yes. They move up by the normal rules and each one gets an email.

**Q3.** If an organiser lowers a trip's places below the number already going, should the change be refused, should existing members keep their places (blocking only new signups), or should the last to sign up be moved back to the waiting list (with an email)?

**A.** Nobody is removed. The trip is over-full and takes no more sign-ups, and the organiser sorts it out. Nobody moves up from the waiting list until it's back below the new number. The tool doesn't throw anyone off a trip by itself.

**Q4.** When a trip is cancelled, should everyone going or waiting be emailed, and what should signup, dropout and edits on a cancelled trip return?

**A.** Yes, everyone signed up or waiting is emailed. The trip stays in the list marked `"cancelled": true`, because a trip that vanishes makes people phone. I haven't thought about what sign-up, drop-out or edits should return on a cancelled trip. Your call.

**Q5.** When an organiser changes a trip's start time or title, should going and waiting members be emailed, and should the reminder move to the new time (without being sent twice if it was already sent)?

**A.** I haven't thought about that. Your call.

**Q6.** How long before a trip should the reminder email go out (e.g. 24 or 48 hours), and should it go only to members who are going, not those waiting?

**A.** Neither. It's one reminder two days before, at 09:00 club time, and only to people with a place. That gives time to fill a freed place before the last 24 hours. Put it in the config as `reminder_days` and `reminder_hour`. The email should say how to drop out.

**Q7.** If the server is restarted or down at reminder time, or the clock jumps forward, should missed reminders still be sent on restart (while the trip hasn't started), exactly once and never duplicated?

**A.** Each reminder is sent exactly once, whatever the restarts or clock jumps. So yes, a missed one goes out once and never twice.

**Q8.** If a trip is created, or someone signs up, less than the reminder lead time before the trip starts, should a reminder still be sent right away or be skipped?

**A.** If someone gets a place after the reminder time has passed, they get the reminder straight away, once.

**Q9.** Should signing up for a trip that has already started or been cancelled be refused, and should dropping out after the trip has started be refused?

**A.** Signing up after the trip has started is refused. Dropping out after the start is refused too, with a plain message saying the trip has started, and they still show as going. I haven't thought about signing up for a cancelled trip. Your call.

**Q10.** If a member who is already going or waiting signs up again, should that be an error or just return their current status? Likewise, if they drop out of a trip they are not on, should it be an error (404/409) or treated as success?

**A.** Not an error. Both just succeed with a 200 and return their current state, including waiting position, and nobody gets a second place. They click twice, and an error makes them phone.

**Q11.** When a member who dropped out signs up again, do they go to the back of the waiting list (or get a place if one is free) like any new person, and is there any limit on repeated sign-ups?

**A.** Yes, like anyone new. If they were waiting, dropped out and signed up again, they go to the back. I haven't thought about a limit on repeated sign-ups. Your call.

**Q12.** When a member on the waiting list drops out, should the people behind them move up (positions renumbered, 1-based) and be notified of their new position?

**A.** Yes, the people behind move up. Positions count from 1 with no gaps or repeats. I haven't thought about emailing them their new position. Your call.

**Q13.** Should GET /trips include past and cancelled trips (marked as such) or only upcoming active ones, in what order, and might filters or paging be needed later?

**A.** Soonest first, and past trips are left out unless asked for. A cancelled trip stays in the list marked `"cancelled": true`. I haven't thought about filters or paging. Your call.

**Q14.** When an organiser deletes a member, should they be removed from all trips they are going to or waiting for (promoting waiting people and emailing them), and should their sessions and login links stop working immediately?

**A.** They're switched off, not deleted, so they can't log in any more. Their places on future trips are freed and passed on by the normal rules, with mail to whoever moves up.

**Q15.** When a member is deleted, should they be emailed, and should their personal data and trip history be erased, kept anonymised, or kept for organisers to see?

**A.** They get no email. Their record is kept and switched off, and past trips still show them, because the club wants its trip history.

**Q16.** How long should a login link stay valid, can it be used only once, should requesting a new link invalidate earlier unused ones, and might the club want to change these durations (I plan: 15 minutes, single-use)?

**A.** Not 15 minutes. A link works for 7 days and can be used more than once. Members open mail days late and click twice, and nothing here is worth stealing. I haven't thought about cancelling older links or changing the numbers. Your call.

**Q17.** How long should a session last before the member must log in again (I plan: 30 days, or until the member is deleted), and should organisers be able to revoke sessions?

**A.** 90 days. I haven't thought about organisers revoking sessions. Your call.

**Q18.** Should POST /login/request for an email that isn't a member look identical to success (200, no email sent) so outsiders can't discover who belongs to the club, or return an error?

**A.** Identical: same status, same body, no email sent. Otherwise anyone could find out who's in the club.

**Q19.** Can organisers create other organisers (POST /members with organiser true), and can a member's organiser status be changed later (and by what call)?

**A.** I haven't thought about that. Your call.

**Q20.** Can an organiser delete or demote themselves, the last remaining organiser, or the ORGANISER_EMAIL person, or should that be refused?

**A.** I haven't thought about that. Your call.

**Q21.** Can organisers sign themselves up for trips like regular members?

**A.** I haven't thought about that. Your call.

**Q22.** Should an organiser be able to sign a member up or remove a member from a trip on their behalf (e.g. someone who phoned in), overriding the places limit if needed?

**A.** Yes, an organiser can sign a member up or drop them out on their behalf by putting `member_id` in the body, and the member is emailed. Some members phone. I haven't thought about overriding the places limit. Your call.

**Q23.** Should members see their own status on a trip (going or waiting, with waiting position) in GET /trips and GET /trips/{id}?

**A.** Yes. A member reading a trip gets `me` with their status: going, waiting, offered or none. They get `position` when waiting. They aren't shown how long the waiting list is or who's on it.

**Q24.** Should regular members see anything about who else is going or waiting (names, phones, emails), or only counts, with details for organisers only?

**A.** A member with a place sees the others going as first name and initial, like "Mary O." A member without a place sees only how many are going. Full names and phone numbers are for organisers only, because phone numbers must not get around.

**Q25.** Should email addresses be unique per member and compared case-insensitively (including at login), with duplicates refused with 409?

**A.** Yes. Every member has their own address, compared ignoring case and spaces, and a second member with the same address is refused. The status code is your call.

**Q26.** Which events should trigger an email: own signup confirmation, waiting-list placement, promotion, dropout confirmation, trip cancelled, time changed, member removed? Is any other event likely to be added soon?

**A.** Whoever gets a freed place is emailed, so nobody misses that they're going. Ask me about specifics.

**Q27.** Should places be refused if zero, negative or non-integer, and should starts_at in the past be refused when creating or editing a trip?

**A.** I haven't thought about that. Your call.

**Q28.** What are the limits and required fields for title and for POST /members (are name and phone mandatory, any format checks on email or phone)?

**A.** I haven't thought about that. Your call.

**Q29.** Should signups be safe when many people click at once (no overbooking), what maximum places, members and trips should I expect, and do you need backups, exports or log retention for DATA_DIR (or might the club outgrow a single process with file storage)?

**A.** Yes, two people asking for the last place at once means exactly one gets it, and a confirmed sign-up must survive the server being killed. It's a club of about 200 members. An organiser needs to take everything out as one file with `GET /export`, and a new server can start from it with `IMPORT_FILE`. Retention and outgrowing one process I haven't thought about. Your call.

**Q30.** Should login requests be rate-limited per email and per client (e.g. max 5 per hour per email), and is a 429 acceptable?

**A.** At most 3 links per email address per hour, counting addresses that aren't members too. Past that no mail is sent, but the reply looks exactly the same, so no 429. I haven't thought about limiting per client.

**Q31.** Should phone numbers and emails be kept out of logs, data files be stored with owner-only permissions, and login tokens and sessions be stored only as hashes on disk?

**A.** I haven't thought about that. Your call.

**Q32.** Is the server reached only over HTTPS via a proxy, so I can treat the https://club.example link as fixed and not handle transport security myself?

**A.** That's up to you.

**Q33.** Should a non-organiser calling an organiser endpoint get 403, a missing or invalid session 401, and an unknown trip or member id 404?

**A.** The codes are your call. Every refusal must carry a `message` in a full plain sentence a member could read, because the screens will show it as it is.

**Q34.** Do you want an audit log of organiser actions and trip events (signups, dropouts, promotions, emails sent and when), visible to organisers, so they can answer 'why didn't I get a place?'

**A.** Yes for things an organiser does for someone else or to a trip: record who, what and when, readable at `GET /log`. When a member says "I never dropped out", someone has to be able to check. I haven't thought about logging the rest.

**Q35.** Should organisers be able to list all members (names, emails, phones) through the API and edit a member's details?

**A.** I haven't thought about that. Your call.

**Q36.** If an email can't be sent (disk problem or invalid address), should the change still go through and the failure be logged, and should organisers be able to resend a failed email or view the outbox through the API?

**A.** Yes, the action still goes through, because a sign-up mustn't be lost because the mail is down. Keep the failed mail and let organisers list failures at `GET /mail/failures`. Resending and viewing the outbox I haven't thought about.

**Q37.** What should the email wording, sender name and club signature be, and should templates be editable by the club without code changes?

**A.** Yes, the wording of every email lives in files under `templates/`, one per kind of mail, so it can be changed without touching code. The secretary will want to reword them.

**Q38.** Should signups close at some cutoff before the trip starts, and should dropouts within a short window before the trip be blocked or flagged as late?

**A.** Sign-ups close when the trip starts. Beyond that I haven't thought about it. Your call.

**Q39.** Should a member be allowed to sign up for two trips that overlap in time, or should we warn or block that?

**A.** I haven't thought about that. Your call.

**Q40.** Should I leave room for later extensions: other trip rules (guests, member-only or level-restricted trips, per-member limits), extra member or trip fields (emergency contact, location, description), other notification channels (SMS, push), and multiple or per-trip reminders?

**A.** Guests aren't for later. A member may bring one named guest per trip now, sent as `guest_name`, who takes a place, with the limit in the config as `guest_limit`. Ask me about specifics.

**Q41.** Does a guest take a place of their own (so a member plus a guest uses two places and counts as two in places_taken), and if only one place is free when a member signs up with a guest, should the sign-up be refused, should both wait, or should the member get the place and the guest wait?

**A.** Yes. The guest takes a place of their own, so a member with a `guest_name` counts as two in `places_taken`. I haven't thought about a member signing up with a guest when only one place is free. Your call.

**Q42.** When a place frees up and the first person waiting needs two places (member plus guest) but only one is free, should they be skipped in favour of the next person who fits, or should everyone wait until two places are free?

**A.** Skip them for now. The next person who needs only one place gets it, and the pair stays first in line until two places are free. An empty seat is worse than a skipped turn.

**Q43.** Can a member add, change or remove a guest after signing up (for example by signing up again with a different or new guest_name, or by dropping only the guest while keeping their own place)? When a member drops out does the guest always go too, and does a freed place go to the next person waiting?

**A.** A member adds a guest later by signing up again with `guest_name`. I haven't thought about changing the guest or dropping only the guest. Your call. When a member drops out, the guest always goes too, because a guest never holds a place alone. The freed place goes to the next person waiting by the normal rules.

**Q44.** Which time zone is 'club time' for the 09:00 reminder (for example Europe/London with daylight saving, or UTC), and should it be a config setting with that default?

**A.** It's the club's own time zone. It's set once in the config as `timezone` and defaults to `Europe/London`. It's used for everything that's sent and shown, because everyone is in one place and "9:00" must mean 9:00.

**Q45.** Is 'offered' a real status for `me` (a freed place held for someone to accept, now or later), or should it only ever be going, waiting or none, with freed places given automatically?

**A.** Yes, it's real. In the last 24 hours before a trip, a freed place isn't given out automatically. Everyone waiting is emailed, and the first to accept with `POST /trips/{id}/accept` gets it. Someone moved up an hour before might never see it, and the seat would go empty. The hours come from `late_window_hours`.

**Q46.** When an organiser signs a member up or drops them out on their behalf, may they exceed the places limit (deliberate overbooking), or must the member go on the waiting list like anyone else? May organisers do this for a trip that has already started, and may organisers sign themselves up for trips like ordinary members?

**A.** I haven't thought about overbooking. Your call. I also haven't thought about organisers acting on a trip that has already started, or about organisers signing themselves up. Your call on both.

**Q47.** May guest names be shown to other members who have a place (for example 'Mary O. +1 guest') or only to organisers, and should a deleted member's name still show to organisers on past trips but never to other members?

**A.** I haven't thought about showing guest names to members. Your call. A switched-off member still shows on past trips, because the club wants its history. Beyond that I haven't thought about it.

**Q48.** How are organisers managed: can organisers make or demote other organisers after the first one, and should the ORGANISER_EMAIL person and the last remaining organiser be protected from deletion or demotion (refused with a clear message)?

**A.** I haven't thought about that. Your call.

**Q49.** Should organisers be able to list all members with their emails and phone numbers, edit a member's details (name, phone, email), and see a member's sign-ups through the API, and may members see their own profile with GET /me?

**A.** I haven't thought about that. Your call.

**Q50.** If an organiser creates a member with the email of a deleted (switched-off) member, should the old record be reactivated with its trip history, a new member be created, or the request refused with 409?

**A.** Every member has their own address, so a second member with the same address is refused. I haven't thought about switching the old record back on. Your call.

**Q51.** What should GET /export contain (members, trips, sign-ups, waiting order, sent-reminder marks, login links, sessions, audit log, failed mail), and should it be organiser-only and logged? If IMPORT_FILE is set but DATA_DIR already holds data, should the server ignore the import, refuse to start, or overwrite, and should an import keep 'reminder already sent' marks so nobody is mailed twice?

**A.** Everything. That means trips, members, places and the waiting order, plus the organiser log and the failed mail. It comes out as one file from `GET /export`, organisers only, so the club can leave. Each reminder must go out exactly once. I haven't thought about whether to log the export, or what to do when `DATA_DIR` already holds data. Your call.

**Q52.** When an organiser changes a trip's start time or title, should going and waiting members be emailed? If the reminder was already sent and the time moves later, should they get a fresh reminder or none; if the time moves earlier and the reminder time has passed, should it go out immediately? Should sign-ups, drop-outs and edits on a cancelled trip be refused with a message like 'This trip has been cancelled'?

**A.** I haven't thought about emails for a changed time or title, or about moving the reminder. Your call. Same for sign-ups, drop-outs and edits on a cancelled trip: your call.

**Q53.** Which events should send email (my list: sign-up confirmed, put on waiting list, got a place from the list, drop-out confirmed, organiser signed you up or dropped you, trip cancelled, trip time or title changed, reminder)? Should waiting members be emailed when their position improves or only when they get a place, should emails be in one language or per member, how should the reminder tell people to drop out (link, reply to the organiser, phone number, and what fixed address or number), and should failed mail be retried automatically and kept indefinitely?

**A.** Whoever gets a freed place is emailed, so nobody misses that they're going. I haven't thought about emailing people when their position improves, about language, or about retrying failed mail. Your call. The reminder must say how to drop out. I haven't thought about the exact method.

**Q54.** What rules apply to trips and sign-ups: should a past starts_at, or places that are zero, negative or not a whole number, be refused? Should a member be blocked from or warned about signing up for overlapping trips? What should guest_limit default to, and is there any cap on guests or sign-ups per member? Will trips need their own reminder time or guest limit, or extra fields (location, description, cost, member-only), and what parameter should GET /trips use for past trips, with organisers seeing cancelled and past trips by default?

**A.** `guest_limit` defaults to 1, and it lives in the config. Past trips are left out unless asked for. I haven't thought about the parameter name, the validation rules, overlapping trips, per-trip settings or extra fields. Your call.

**Q55.** Security and operations: may I assume HTTPS at club.example with a fixed base_url config value, store login links and sessions only as hashes, keep data files owner-only and phone numbers/emails/tokens out of logs, and make GET /log and GET /mail/failures organiser-only (and what should each entry show)? Should a new login request invalidate older links, and deleting a member kill their links and sessions? Should I limit body and field sizes and avoid mass email from repeated sign-up/drop-out loops, and do config changes (reminder_days, reminder_hour, guest_limit) apply to existing trips or only new ones, with a restart being acceptable?

**A.** HTTPS and the base URL are up to you. Yes, `GET /log` and `GET /mail/failures` are for organisers only. Each log entry shows `at`, `by`, `action`, `member` and `trip_id`. A switched-off member can't log in any more. Config is read at start, so a restart is fine. Hashing, file permissions, keeping data out of logs, older links, size limits and email loops I haven't thought about. Your call.
