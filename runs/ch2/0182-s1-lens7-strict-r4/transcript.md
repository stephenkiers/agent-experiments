# Questions put to the client, and the client's answers

**Q1.** When a place opens on a full trip (someone drops out, places are increased, or a member is removed), should the first waiting person be promoted automatically, strictly in order, with an email and no need to confirm? Or should an organiser decide, or the person confirm within a deadline? What if the next person on the list has since been deleted?

**A.** Yes, automatically. The first person waiting gets the place and an email, with no confirming and no organiser needed. It's fair and it's no work for anyone. Members aren't deleted: a removed member is switched off and their places go to the next person in the usual way.

**Q2.** If an organiser raises a trip's places, should enough waiting people be promoted at once, in order, to fill the new places?

**A.** Yes. The people waiting move up by the normal rules and each gets an email.

**Q3.** If an organiser lowers places below the number already going, should the request be refused, should everyone keep their place and new signups just be blocked, or should the latest signups be moved to the waiting list (with notice)?

**A.** Nobody gets removed. Everyone keeps their place, the trip is over-full and takes no new sign-ups, and the organiser sorts it out. The tool doesn't throw anyone off a trip by itself.

**Q4.** If a member signs up for a trip they are already going on or waiting for, should that be refused with an error or return their current status and position?

**A.** Return their current state, with a 200 and the same place or waiting position as before. They click twice, and an error makes them phone the organiser.

**Q5.** What should happen when a member drops out of a trip they are not signed up for (error or harmless 200)? When someone on the waiting list drops out, should those behind move up, and should anyone be emailed about it?

**A.** A harmless 200 that returns their current state. They click twice and errors make them phone. When someone waiting drops out, the people behind them close up, so there are no gaps in the order. I haven't thought about whether anyone gets emailed about that. Your call.

**Q6.** If a member drops out and later signs up again, do they go to the back of the waiting list? Can a member be on the waiting list for several trips at once? Should repeated signup/dropout be limited?

**A.** Yes, someone who drops off the waiting list and signs up again goes to the back. I haven't thought about waiting on several trips at once or about limiting repeats. Your call.

**Q7.** Should signup be refused (and with what status and message) for trips that have already started or are cancelled? Should signup close at a cutoff before the trip?

**A.** Nobody can sign up once a trip has started, and the refusal carries a `message` in a plain sentence a member could read. The status code is up to you. I haven't thought about cancelled trips or a cutoff before the start. Your call.

**Q8.** Should a member who is going be allowed to drop out freely close to the start time, or be blocked or flagged after a cutoff (e.g. 24 hours before)?

**A.** Let them drop out right up to the start. An empty seat we don't know about is the worst thing, so I'd rather hear about it late than not at all.

**Q9.** Can organisers sign a member up to a trip or remove a member from a trip on their behalf (e.g. phone signups, no-shows), and should those people be emailed? Should organisers be able to manually reorder or promote waiting-list entries, now or later?

**A.** Yes. An organiser can sign a member up or drop them out by passing `member_id`, and the member is emailed. Some members phone. I haven't thought about manual reordering. Your call.

**Q10.** When an organiser deletes a member, should their places and waiting spots be released (promoting the next person), their sessions and login links stop working immediately, and the member be emailed? Should an organiser be able to restore a deleted member?

**A.** Don't delete them, switch them off. They can't log in, their places on future trips are freed and passed on to whoever is waiting, and past trips still show them. They don't get an email. I haven't thought about restoring them. Your call.

**Q11.** When a trip is cancelled, should everyone going or waiting be emailed, and should its reminder be suppressed? Should the trip stay visible, marked as cancelled? Can it be cancelled twice, and can an organiser undo a cancellation (reopen the trip)?

**A.** Yes. It stays in the list with `cancelled: true`, and everyone signed up or waiting gets an email. A trip that vanishes makes people phone. I haven't thought about suppressing the reminder, cancelling twice or reopening. Your call.

**Q12.** How long before a trip should the reminder go out (e.g. 24 or 48 hours), and should it go only to people going, not those waiting? Should the timing be configurable per trip or globally, or allow multiple reminders later? If someone signs up after the reminder time has passed, do they get one immediately or none?

**A.** One reminder, two days before at 09:00 club time, only to people with a place, and it tells them how to drop out. Two days leaves time to fill a freed place. The timing is set once for the club in `config.json` as `reminder_days` and `reminder_hour`. Anyone who gets a place after the reminder time gets it at once, one time.

**Q13.** If the server restarts, or the clock jumps forward past one or more reminder times, should every missed reminder and unsent email still go out exactly once and never twice?

**A.** Each reminder goes out exactly once, never twice and never missed, whatever happens with restarts or the clock.

**Q14.** If an organiser changes a trip's start time, should going and waiting members be emailed and the reminder moved to the new time? What if the new start is in the past or the new reminder time has already passed?

**A.** I haven't thought about that. Your call.

**Q15.** How long should a login link stay valid, should it be single-use, and should requesting a new link invalidate earlier unused ones? (One developer would default to 15 minutes, single use.)

**A.** Seven days, and it can be used more than once. Members open mail days late and click twice, and nothing here is worth stealing. I haven't thought about whether a new link cancels the old ones. Your call.

**Q16.** How long should a session last before the member must log in again (one developer would default to 30 days, checked against the clock in now.txt)? Should a second login keep earlier sessions valid? Might other login methods (password, SSO) be added later behind the same session mechanism?

**A.** 90 days. I haven't thought about earlier sessions. The way a member is identified does need to be swappable by a setting: `AUTH=header` trusts the `X-Member-Email` header and sends no links. The national association plans one login for all clubs.

**Q17.** Should a login request for an email that isn't a member return the same 200 with no email sent, so membership isn't revealed, or would you prefer an explicit error?

**A.** The same reply either way, same status and same body. Otherwise anyone can find out who's in the club.

**Q18.** Can members see who else is going or waiting (names, phones, emails), or only counts, with names and phone numbers visible to organisers only?

**A.** A member who has a place sees the others going as first name and initial, like "Mary O.". A member without a place sees only how many are going. Phone numbers and full names are for organisers only, because phone numbers mustn't get around.

**Q19.** Should members see their own status on a trip (going, waiting with position, not signed up), e.g. a my_status field in GET /trips and GET /trips/{id}?

**A.** Yes, on the trip view, but call it `me` rather than my_status. It holds a `status` of going, waiting, offered or none, plus their `position` when waiting. They aren't shown how long the waiting list is or who's on it.

**Q20.** Can organisers create other organisers (organiser: true in POST /members) or promote/demote them? Can an organiser remove or demote the first organiser (ORGANISER_EMAIL), the last remaining organiser, or themselves? Can an organiser also sign up to trips as a member?

**A.** I haven't thought about that. Your call.

**Q21.** Should GET /trips include past and cancelled trips (with a cancelled flag), or only upcoming active ones by default?

**A.** Soonest first, with past trips left out unless asked for. Cancelled trips stay in the list, marked cancelled.

**Q22.** What should POST /members do when the email already exists (refuse or update)? Should email matching for login and uniqueness ignore case and surrounding spaces?

**A.** Refuse it, because every member has their own address. Yes, compare addresses ignoring case and spaces.

**Q23.** Should members be added only by organisers (POST /members organiser-only, no self-registration)?

**A.** Yes, only organisers add members, and nobody registers themselves. The club knows its members, and open sign-up invites strangers on to trips.

**Q24.** What validation rules apply: places zero, negative, non-integer, huge or capped; empty title; malformed starts_at or one without a Z; a start time in the past or too far ahead; missing or empty name or phone in POST /members? Is there any limit on how many trips one member can be going on?

**A.** I haven't thought about that. Your call.

**Q25.** Can places or starts_at be changed on a cancelled trip or one that has already started, or should that be refused?

**A.** I haven't thought about that. Your call.

**Q26.** Should organiser-only endpoints return 403 for members and a missing, expired or invalid session return 401? Should error responses carry a plain-language message the front end can show directly (e.g. 'This trip is full')?

**A.** The status codes are up to you. Every refusal must carry a `message` that a member could read, in a full plain sentence, because the screens will show it as it is.

**Q27.** If two signups arrive at the same moment for the last place, can I assume exactly one gets the place and the other is waitlisted (serialised handling)?

**A.** Yes, exactly one gets it and the other waits, in order. A sign-up that was confirmed must also survive the server being killed.

**Q28.** Which events should trigger an email (signup confirmed, waitlisted, promoted, dropped out, cancelled, time/title changed, places reduced, removed from club)? Should members get a confirmation for their own signup or drop-out? Should the list be easy to change later?

**A.** The one that matters most is that whoever is moved up off the waiting list gets an email. Ask me about specifics.

**Q29.** Should emails include other people's personal details (e.g. names of who dropped out), or only the recipient's own information?

**A.** I haven't thought about that. Your call.

**Q30.** If an email can't be written (disk full etc.), should the action still succeed with a retry later, or should the request fail?

**A.** The action still succeeds. A sign-up mustn't be lost because the mail is down. Keep the failed mail, and let organisers list the failures at `GET /mail/failures`.

**Q31.** Should organiser actions (create, edit, cancel, delete member, change places) be recorded in an audit log visible to organisers? Should organisers also see a record of who was emailed and why, or is the outbox enough?

**A.** Yes. Anything an organiser does for someone else or to a trip is recorded with who and when, and organisers can read it at `GET /log`. When a member says "I never dropped out", someone has to be able to check. I haven't thought about a record of emails.

**Q32.** Should organisers be able to see an overall list of members (names, emails, phones) and which trips each is on, even though the contract has no such endpoint? Is it acceptable that organisers see phone numbers of everyone signed up?

**A.** I haven't thought about a member list. Yes, organisers seeing phone numbers is fine. Phone numbers are for organisers only.

**Q33.** Should login requests be rate-limited per email address or client (e.g. 5 per hour) to prevent email spam and token guessing?

**A.** Yes, at most 3 login links per email address per hour, counting addresses that aren't members too. The reply stays the same either way. It stops someone filling a member's inbox.

**Q34.** How long should personal data (names, phones, emails, outbox files) be kept for past trips and removed members? When a member is deleted, should their history be kept (anonymised) or fully erased, given possible GDPR requirements?

**A.** A removed member is switched off, not erased, and past trips still show them. The club wants its trip history. I haven't thought about how long to keep things. Your call.

**Q35.** Is plain JSON files under DATA_DIR (written atomically) fine for about 200 members and a few dozen trips, or do you need backups, an export, or storage that can later move to a database?

**A.** The storage is up to you. What I need is that an organiser can take everything out as one JSON file with `GET /export`, and that a new server can start from it with `IMPORT_FILE`. The club must be able to leave.

**Q36.** Do trips need states beyond active and cancelled (draft, closed for signup, completed)? Will members or trips later get extra fields (emergency contact, dietary needs, location, price, deadline)? Are roles beyond member and organiser expected (trip leader, treasurer)?

**A.** I haven't thought about that. Your call.

**Q37.** Is email the only notification channel, or might SMS/push be added? Will other systems need webhooks/events, or is polling enough? Should email wording be fixed text or editable templates later?

**A.** I haven't thought about SMS or webhooks. How mail is sent should be swappable by a setting, `MAIL_SENDER`, because we'll move to a mail service later. The wording goes in editable files under `templates/`, one per kind of mail, because the secretary will want to reword them.

**Q38.** Should the API be versioned (e.g. /v1) since another team is building screens on it, or is the contract final?

**A.** That's up to you.

**Q39.** Should the service accept connections only from 127.0.0.1, with HTTPS handled by a reverse proxy outside the service?

**A.** That's up to you.

**Q40.** Should the server write a plain-text log of errors and email failures to DATA_DIR that a helper can read when something goes wrong?

**A.** That's up to you.

**Q41.** What time zone is 'club time' for the 09:00 reminder and for times written in emails (an IANA zone such as Europe/London, following daylight saving), and should it be a setting in config.json next to reminder_hour?

**A.** Yes, one zone for the whole club, set once in `DATA_DIR/config.json` as `timezone`, an IANA name, and `Europe/London` if it's left out. Everyone is in one place, so "9:00" must mean 9:00. Times in mail are written in that zone as 24-hour `HH:MM`.

**Q42.** Besides the email to someone moved up from the waiting list, which other events should send an email: sign-up confirmed, put on the waiting list, drop-out confirmed, waiting position improved, an organiser signing someone up or dropping them, and a trip's start time or title changing?

**A.** When an organiser signs a member up or drops them out on their behalf, the member gets an email. Some of them phone, so they need to know it was done. I haven't thought about the others. Your call.

**Q43.** Your `me` status lists 'offered', but promotion from the waiting list is automatic with no confirming. Should 'offered' ever appear, or can I leave it out (or only leave room for a possible future 'accept within a deadline' step)?

**A.** Keep it. In the last 24 hours before a trip, a freed place isn't given automatically. Everyone waiting is emailed, and the first to accept gets it with `POST /trips/{id}/accept` and `{}`, which answers 200 `{"status": "going"}`. Someone moved up an hour before may never see it, and the seat goes empty. The hours are `late_window_hours` in the config.

**Q44.** If an organiser moves a trip's start time, should the reminder be re-timed to the new start, and if the old reminder was already sent, should going members get a second reminder or only a change notice? Should moving a start time into the past be refused or allowed to correct mistakes?

**A.** I haven't thought about that. Your call.

**Q45.** Reminder edge cases: if the server was down or the clock jumped past a reminder time, should the reminder still be sent if the trip has not started (and skipped if it has)? Should it be skipped if the trip is cancelled or switched off, or the member deactivated, before it goes out? If reminder_days or reminder_hour changes later, should trips already reminded stay reminded, with only unsent reminders moving to the new time?

**A.** Each reminder goes out exactly once, never twice and never missed, whatever happens with restarts or the clock. I haven't thought about the cancelled, switched-off or changed-setting cases. Your call.

**Q46.** If an organiser adds a member whose email belongs to a switched-off member, should that bring the old member back with the same id and history, or be refused as a duplicate? Also: may an organiser sign up or drop out a switched-off member via member_id, and should switching off the only organiser (or the ORGANISER_EMAIL member) be refused?

**A.** Refuse it as a duplicate, because every member has their own address. I haven't thought about bringing old members back, signing up a switched-off member, or switching off the only organiser. Your call.

**Q47.** Trip rules: should a member be allowed to sign up for two trips that overlap in time (allowed, warned or refused)? Should sign-up close from the exact start time (and drop-out too)? Is `places: 0` allowed? If a trip is over-full (more going than places), should promotion wait until going drops below places?

**A.** I haven't thought about overlapping trips or `places: 0`. Your call. Sign-up closes once the trip has started. Dropping out after the start is refused with a plain message saying the trip has started, and they stay listed as going. On an over-full trip, a drop-out moves nobody up until the number going is below the places.

**Q48.** The setting `AUTH=header` lets anyone who can reach the server act as any member just by sending an email in a header. Is it OK that I only allow it when set explicitly, print a loud startup warning, and bind to 127.0.0.1 for a trusted proxy? With it on, should `X-Member-Email` replace `Authorization: Bearer`, with `/login/request` and `/login` doing nothing or returning an error?

**A.** With `AUTH=header` the caller is the member whose address is in `X-Member-Email`. No links are sent, and `POST /login/request` is refused. It's there because the national association plans one login for all clubs. The warning and the binding are up to you.

**Q49.** Permissions: is it OK that only organisers can pass `member_id` to sign up or drop out someone else, and a member passing another person's `member_id` is refused? Do helpers who only check the log or failed mails need a read-only role? Should organisers get a list of all members with ids (to sign someone up by phone)? Can members edit their own name, phone or email, or only organisers?

**A.** Yes, only organisers can pass `member_id`, and a member doing the same is refused. I haven't thought about a read-only role, a member list, or members editing their own details. Your call.

**Q50.** Should `GET /export` leave out login tokens and sessions (so the file can't be used to get into accounts and everyone logs in again after an import), and include only members, trips, signups, waiting lists and the audit log? What should IMPORT_FILE do if DATA_DIR already has data: ignore, refuse to start, or overwrite?

**A.** The export has to be everything, and that includes the organiser log and the failed mail as well as members, trips, places and waiting order. The club must be able to leave. I haven't thought about tokens and sessions, or about `IMPORT_FILE` when `DATA_DIR` already has data. Your call.

**Q51.** Failed mail: should `GET /mail/failures` hide login links so an organiser can't use one to log in as another member? When a mail fails to write, should the server retry by itself (and how often, dropping it from the list on success), or only list it for a human to resend?

**A.** I haven't thought about that. Your call.

**Q52.** May the secretary's templates in templates/ use placeholders such as {name}, {trip_title} and {starts_at}, with me choosing which each mail gets? If a template file is missing, broken or has an unknown placeholder, should the server fall back to built-in wording and log the problem, or should that mail count as failed?

**A.** I haven't thought about that. Your call.

**Q53.** Should the log at `GET /log` also record every member sign-up, drop-out and promotion (not just organiser actions), so a helper can check who did what? Where should the failed-mail records, audit log and server log live, and how long should they be kept (forever under DATA_DIR, with log rotation)? May I rewrite the data file atomically on each change with a backup of the previous version, and name outbox files to sort in send order, and may they be deleted or archived?

**A.** The log at `GET /log` is for anything an organiser does for someone else or to a trip, with who and when. That covers the "I never dropped out" case. I haven't thought about logging members' own actions. Where things live, how long they're kept, and the file handling are up to you.

**Q54.** Config and settings: should config.json live in the repository root or in DATA_DIR, and apply on restart or while running? If it is missing or has invalid reminder_days or reminder_hour, should the server start with defaults (2 days, 09:00) or refuse to start? If ORGANISER_EMAIL changes on a later restart, should it add a new organiser or apply only on first start? For `MAIL_SENDER`, what is the other option besides the outbox (a named stub such as `smtp`, or a club-supplied command or module)?

**A.** It lives at `DATA_DIR/config.json` and is read at start. Every key is optional with its default, but a broken file or bad value means it refuses to start with one plain line and a non-zero exit, never a silent fallback. `MAIL_SENDER` names an importable Python module with `send(message)` that gets the dict that would have gone to the outbox, and the outbox is the default. I haven't thought about `ORGANISER_EMAIL` changing. Your call.

**Q55.** Should trips carry extra details such as a meeting point, description or leader's contact, shown to members and included in the reminder, or are title and start time enough? Should some refusal messages tell members who to contact (e.g. 'Please phone the organiser on ...'), and if so what contact text should go in config.json?

**A.** I haven't thought about that. Your call.
