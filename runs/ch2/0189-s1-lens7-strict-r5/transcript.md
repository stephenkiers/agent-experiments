# Questions put to the client, and the client's answers

**Q1.** When a member drops out of a full trip and people are waiting, should the first waiting person automatically get the place and an email (skipping anyone since deleted), or should an organiser decide? Should the promoted person have a deadline to confirm, or simply get the place?

**A.** Automatically. The freed place goes to the first person waiting and they're emailed that they're on. No organiser work and no deadline to confirm, they simply have the place.

**Q2.** When an organiser raises a trip's places, should waiting people be promoted automatically in waiting order, and emailed?

**A.** Yes. They move up by the normal rules, in waiting order, and each one gets an email.

**Q3.** When an organiser lowers a trip's places below the number already going, should the change be refused, should everyone keep their place (the trip stays over-full and new signups are blocked), or should the latest signups be moved to the waiting list (with an email)?

**A.** Everyone keeps their place. The trip is over-full, takes no more sign-ups, and the organiser sorts it out. The tool doesn't throw anyone off a trip by itself.

**Q4.** When an organiser deletes a member, should their trip places and waiting entries be released (promoting waiting people), their sessions and unused login links be invalidated immediately, and should they be told by email?

**A.** They're switched off, not deleted, so they can't log in any more. Their places on future trips are freed and passed on to whoever's waiting. They don't get an email.

**Q5.** When a member is deleted, should their personal data (name, phone, email) be erased, or should past trip records keep their name? Should the organiser see a record of the removal?

**A.** Don't erase them. The member is switched off and past trips still show them, because the club wants its trip history. Yes, the removal goes in the organiser record at `GET /log`, with who did it and when.

**Q6.** When a trip is cancelled, should everyone going or waiting be emailed?

**A.** Yes, everyone signed up or waiting gets an email. The trip stays in the list marked `cancelled: true`, because a trip that vanishes makes people phone.

**Q7.** Should signup and dropout be refused for a cancelled trip, and should signup be refused for a trip that has already started (and what about duplicate signups, see below)? Should reminders be skipped for cancelled trips?

**A.** Nobody can sign up for a trip that has started. I haven't thought about cancelled trips, for sign-ups, drop-outs or reminders. Your call.

**Q8.** If an organiser changes a trip's start time, should going and waiting members be emailed, and should the reminder be rescheduled to the new time (and re-sent if it was already sent)?

**A.** I haven't thought about that. Your call.

**Q9.** How long before a trip should the reminder go out (e.g. 24 hours), should it go to people going only or also to those waiting, and should the lead time be configurable per trip or changeable by organisers later?

**A.** Two days before, at 09:00 club time, and only to people with a place. Two days leaves time to fill a freed place before the last 24 hours. It's not per trip. The numbers live in `DATA_DIR/config.json` as `reminder_days` and `reminder_hour`, because the committee will argue about them.

**Q10.** Reminder edge cases: if the reminder time has already passed when a trip is created or moved, should a reminder be sent or skipped? If the server was down or the clock jumps forward past several reminder times, should missed reminders be sent once each on restart? Must a reminder never be sent twice (even across restarts or a clock moved backwards), with all trips, signups, waiting lists, sessions and reminder state surviving a restart?

**A.** I haven't thought about a trip created or moved after its reminder time. Your call. After a restart or a clock jump, each reminder goes out exactly once, never twice. And yes, a confirmed sign-up has to survive the server being killed.

**Q11.** Which events should trigger an email to a member (signup confirmation, moved to waiting, promotion, dropout confirmation, trip changed, trip cancelled, removal from the club), what should each say (trip, time, going or waiting, club name), and should the organiser who made a change also get an email?

**A.** Plain text mail, with replies going to the trip's contacts by name, never a no-reply address. Each mail file carries `reply_to`, because members reply to emails and a person has to get it. Ask me about specifics.

**Q12.** How long should a login link stay valid (e.g. 15 minutes), may it be used only once, and how long should a session last (e.g. 30 days)?

**A.** A link works for 7 days and can be used more than once. Staying logged in lasts 90 days. Members open mail days late and click twice, and nothing here is worth stealing.

**Q13.** If a login link is used twice, used after expiry, or a newer link was requested for the same person, should the older link still work? Should a new login invalidate older sessions?

**A.** Used twice, it still works. After the 7 days it doesn't. I haven't thought about newer links or older sessions. Your call.

**Q14.** If someone not in the club (or a deleted member) requests a login link, should we answer 200 identically and send nothing, so membership isn't revealed, even though helpers then can't tell members why no link arrived?

**A.** Yes, the same reply whether or not the address belongs to a member, and nothing is sent to a stranger or a switched-off member. Otherwise anyone can find out who's in the club.

**Q15.** Should repeated login requests per email (e.g. max 5 per hour) and failed token attempts be rate-limited, returning 429?

**A.** At most 3 links per address per hour, and that counts addresses that aren't members too. Don't return 429: the fourth request just sends no mail and gets the same reply as before. I haven't thought about failed token attempts. Your call.

**Q16.** What statuses do you want for a missing, invalid or expired session (401), a member calling an organiser-only endpoint (403), an unknown trip or member id (404), and malformed JSON or wrong types (400)?

**A.** The exact codes are your call. What matters to me is that every refusal carries a `message` in a full plain sentence a member could read, because the screens will show it as it is.

**Q17.** Should signing up twice for the same trip (already going or waiting) be refused with an error, or just return the current status?

**A.** Just return the current state with a 200, including their waiting position if they're waiting. They click twice, and an error makes them phone.

**Q18.** Should dropping out be allowed at any time up to the start, or is there a cutoff (e.g. 24h before) after which only an organiser can remove someone? Should dropout be refused after the start?

**A.** There's no cutoff before the start. Once the trip has started it's too late: the drop-out is refused with a plain message saying so, and they still show as going.

**Q19.** Should a member who drops out and later signs up again go to the back of the waiting list, with no penalty?

**A.** Yes, they go to the back. No other penalty.

**Q20.** Should members see their own status and waiting position (starting at 1) when fetching a trip, and should positions shift (with an email about the change) when someone ahead drops out?

**A.** Yes, a member sees their own state under `me`, going, waiting with their `position` counted from 1, offered, or none. They aren't shown how long the list is or who's on it. I haven't thought about emailing people when their position shifts. Your call.

**Q21.** Should concurrent signups for the last place be handled safely so places are never exceeded (one going, the other waiting)?

**A.** Yes, exactly one gets the last place and the other waits. A double-booked seat strands someone.

**Q22.** Can organisers create other organisers (POST /members with organiser true) and promote or demote existing members later, or only the first organiser?

**A.** Only an organiser can add members with `POST /members`. I haven't thought about promoting or demoting people later. Your call.

**Q23.** Should the last remaining organiser be protected from deletion or demotion, and can an organiser delete themselves?

**A.** I haven't thought about that. Your call.

**Q24.** Can organisers sign members up or drop them out on their behalf (e.g. phone requests), including adding someone above the place limit?

**A.** Yes, an organiser can sign a member up or drop them out by putting `member_id` in the body, and the member is emailed. Some members phone. I haven't thought about going above the place limit. Your call.

**Q25.** Can an organiser also sign up for trips as a member?

**A.** I haven't thought about that. Your call.

**Q26.** Should organisers be able to list all members (email, phone, organiser flag) and edit a member's details such as phone, email or organiser flag?

**A.** I haven't thought about that. Your call.

**Q27.** Are member emails unique and case-insensitive? What should POST /members do when the email already exists (409), including one belonging to a previously deleted member?

**A.** Yes, every member has their own address, compared ignoring case and spaces, and a second member with the same address is refused. The status code is your call. I haven't thought about a switched-off member's address.

**Q28.** Should members see who else is going (names only) or only the count, and can they see other members' names, phones or emails anywhere? Or only organisers, as in the contract?

**A.** A member with a place sees the others going as first name and initial, like "Mary O.". A member without a place sees only how many are going. Phone numbers and full names are for organisers only, because phone numbers mustn't get around.

**Q29.** Do members need a 'my trips' list of their own signups and waiting positions, or is GET /trips/{id} enough?

**A.** I haven't thought about that. Your call.

**Q30.** Should members be able to view, add or edit their own name and phone, or request deletion of their data themselves, or is that organiser-only?

**A.** I haven't thought about that. Your call.

**Q31.** Should GET /trips show past and cancelled trips (marked as such) to members and organisers or hide them, in what order (soonest first), and is any limit or paging needed?

**A.** Soonest first, and past trips left out unless asked for. Cancelled trips stay in the list marked `cancelled: true`. I haven't thought about paging. Your call.

**Q32.** Validation for POST /trips and PATCH: is places of 0, negative or non-integer acceptable, is there a maximum, and what about an empty title, a malformed starts_at, offsets or missing Z (accept and convert, or refuse), and a starts_at in the past?

**A.** I haven't thought about that. Your call.

**Q33.** Can a member sign up for two trips that overlap in time, and is there any signup deadline or per-member limit now or later?

**A.** I haven't thought about that. Your call.

**Q34.** Should organisers see an audit log of who did what and when (signups, dropouts, promotions, cancellations, removals) to answer 'why am I not on the trip?' disputes, or is the current state enough?

**A.** Yes. Anything an organiser does for someone else, or to a trip, is recorded with who and when, and organisers read it at `GET /log`. When a member says "I never dropped out", someone has to be able to check.

**Q35.** Should organisers be able to undo things: reinstate a removed member with old signups, un-cancel a trip, or put someone back on a trip they dropped from?

**A.** I haven't thought about that. Your call.

**Q36.** Outbox and logs: should organisers see which emails were sent and whether they succeeded, should outbox files be cleaned up or kept (and roughly how many emails per day), and should the server log requests, emails and errors to stdout/file without phone numbers or tokens?

**A.** If a mail fails, the action still goes through. The failed mail is kept, and organisers can list failures at `GET /mail/failures`. Cleanup and volume I haven't thought about. Logging is up to you.

**Q37.** Data handling: is it enough to copy DATA_DIR for backup or do you need an export, how long should personal data be kept after trips pass, and is it OK to store tokens and sessions only as hashes with restrictive file permissions on DATA_DIR?

**A.** Copying the folder isn't enough. An organiser should be able to take everything out as one JSON file with `GET /export`, and a new server started with `IMPORT_FILE` comes back the same, because the club must be able to leave. I haven't thought about how long to keep data. Hashing and file permissions are up to you.

**Q38.** Startup and clock: if now.txt is missing or unparseable should real time or the last good value be used, and should ORGANISER_EMAIL be ignored on restart if that person already exists or was deleted?

**A.** I haven't thought about that. Your call.

**Q39.** Future growth: might other roles (e.g. trip leaders), other notification channels (SMS, WhatsApp, push), extra trip fields (location, cost, description), or volume well beyond ~200 members be needed, so that I should keep these swappable or extensible?

**A.** How mail is sent has to be swappable by a setting: `MAIL_SENDER` names a Python module with `send(message)`, and the default writes to the outbox. The club will move to a mail service later. Ask me about specifics.

**Q40.** Which time zone is 'club time' for the 09:00 reminder (e.g. Europe/London, with daylight saving, rather than UTC)? Should it be a `timezone` setting in config.json, and should times shown in emails use it too?

**A.** Yes, the club's own zone, set once, and used for everything shown and sent, because everyone is in one place and "9:00" has to mean 9:00. Put it in `DATA_DIR/config.json` as `timezone`, an IANA name like `Europe/London`, which is the default if it's absent. Times in mail are written in that zone as 24-hour `HH:MM`.

**Q41.** Who are a trip's contacts for the reply_to address? Options: one or more named organisers (name and email) set on each trip in POST /trips and PATCH, all organisers, or one shared club-wide address (and what is it). What should reply_to be when none is set? Should organisers' personal emails or phones ever be exposed to members through mail?

**A.** Any organiser can do anything on any trip. Each trip has a list of `contacts` chosen from the organisers, set with `PATCH /trips/{id}`, and it starts as the organiser who made the trip. Replies go to all of them in `reply_to`, and if none is left they go to the `club_contact` address in the config. I haven't thought about phones in mail. Your call.

**Q42.** You listed `offered` as a member state on a trip, but a freed place goes straight to the first person waiting with no confirmation step. Is `offered` a real state, or should `me` only ever be going, waiting or none (with `offered` kept only for later)?

**A.** `offered` is a real state. In the last 24 hours before a trip a freed place isn't given automatically: everyone waiting is emailed and the first to accept with `POST /trips/{id}/accept` gets it. Someone moved up an hour before might never see it, and the seat would go empty.

**Q43.** Should GET /export and IMPORT_FILE carry everything needed to continue (members including switched-off ones, trips, signups, waiting order, organiser log, sent-reminder state, failed mail, config) but leave out sessions and login links, so everyone must request a fresh link after a move? If a new server starts with IMPORT_FILE while DATA_DIR already holds data, should it refuse to start, and should ORGANISER_EMAIL be ignored when the import already contains organisers?

**A.** Yes, everything comes out as one JSON file from `GET /export`, including the organiser log and the failed mail, and a server started with `IMPORT_FILE` comes back the same. The club must be able to leave. Sessions and links, a non-empty `DATA_DIR`, and `ORGANISER_EMAIL` I haven't thought about. Your call.

**Q44.** Should the system refuse to delete or demote the last remaining active organiser, and may organisers promote or demote members through an organiser-only endpoint (PATCH /members/{id})? Is organiser/member the final role model, or do you have helpers (e.g. a trip leader) who should see a trip's going list with phone numbers, so roles should be a permission table that can be extended?

**A.** I haven't thought about the last organiser, promoting or demoting, or helper roles. Your call.

**Q45.** Capacity and cancellation rules: should an organiser be refused when signing a member up above the place limit (they must raise places first, so over-full arises only from lowering places)? For cancelled trips, should signup and dropout be refused with a plain message and no reminders sent?

**A.** I haven't thought about an organiser going above the place limit, or about cancelled trips. Your call.

**Q46.** Reminder edge cases: if someone is promoted from the waiting list after the reminder time has passed (but before the trip starts), do they get a reminder straight away or does the promotion email suffice? If a trip is created inside the two-day window, or moved to a time whose reminder has already passed, should the reminder be sent once immediately (never for a trip already started)? When a trip is moved, should going and waiting people be emailed and the reminder rescheduled? What happens to scheduled reminders when reminder_days or reminder_hour change?

**A.** Someone who gets a place after the reminder time gets the reminder straight away, once. Trips created or moved inside the window, emailing people about a moved trip, and changed reminder settings I haven't thought about. Your call.

**Q47.** When a member is deleted (switched off): should their email stay reserved so a new member with the same address is refused (reactivation only by an organiser-only action), should their sessions stop working immediately, should they keep their history on past trips (marked as removed for organisers), and should they be absent from member-visible going lists?

**A.** They can't log in any more, so their sessions shouldn't work. Past trips still show them, because the club wants its trip history. Keeping their address reserved and hiding them from member lists I haven't thought about. Your call.

**Q48.** What may members see? Should a member see and edit only their own name and phone, with email changes organiser-only? Should members never see anyone else's email, and see others only as short names like 'Mary O.' (how should single-word names or multi-part names like 'Ana de la Cruz' appear)? Should a member who is not going see only the count going, with full emails and phones available only through organiser-only endpoints?

**A.** A member with a place sees the others going as first name and initial of the last word, like "Mary O.", so "Ana de la Cruz" is "Ana C." and a one-word name is shown whole. A member without a place sees only how many are going. Phone numbers and full names are for organisers only, because phone numbers mustn't get around. Members editing their own details I haven't thought about. Your call.

**Q49.** Should GET /export, GET /log and GET /mail/failures be organiser-only, with the export excluding login tokens and session secrets? Should the log store only member and trip ids (no phones or tokens), and should reminder and notification emails carry trip details only, never other attendees' names or phones? Should data files be written readable only by the server user (0600/0700) with tokens and sessions stored only as hashes? Should an organiser be able to see who has dropped out of a trip, or is GET /log enough?

**A.** Yes, `GET /export`, `GET /log` and `GET /mail/failures` are organiser-only. The log records who did what and when, with `by` and `member` as email addresses, not just ids. File permissions and hashing are up to you. Tokens in the export, what goes in reminder mail, and seeing drop-outs beyond the log I haven't thought about. Your call.

**Q50.** Login security: should newer login links or sessions leave older ones valid (multiple devices), with failed token attempts throttled per client IP (e.g. 10 failures in 10 minutes, plain 4xx)? Should the server bind only to 127.0.0.1 and leave HTTPS/TLS to a reverse proxy?

**A.** I haven't thought about newer links or older sessions, or about throttling failed token attempts. Your call. Binding and TLS are up to you.

**Q51.** What is the club's name and how should emails be signed (name or role so helpers recognise them), and is there fixed text you want in every email, such as how to drop out? Should the club name, login link base URL (https://club.example, e.g. BASE_URL), and email wording and user-facing messages live in config.json or editable templates in one central place, and should config.json be re-read when needed so changes apply without a restart?

**A.** The club's name is `club_name` in `DATA_DIR/config.json`, read at start. The reminder must say how to drop out. All the email wording lives in files under `templates/`, one per kind of mail, read at start, because the secretary will want to reword them. The base URL and re-reading without a restart I haven't thought about. Your call.

**Q52.** When a mail fails to send, should the server retry automatically (how often, how many times), and should organisers be able to resend or dismiss a failed mail via the API, or is listing at GET /mail/failures enough? Is `MAIL_SENDER`'s `send(message)` given a dict with exactly the outbox fields (to, subject, body, kind, reply_to), with a raised exception meaning failure?

**A.** Yes, `send(message)` gets the same dict that would have been written to the outbox. If sending fails, the action still succeeds and the failed mail is kept for `GET /mail/failures`. A sign-up mustn't be lost because the mail service is down. Retrying, resending and dismissing I haven't thought about. Your call.

**Q53.** Should trips carry optional free-text fields such as a meeting point or description so reminder and confirmation emails say where to be, and may trips accept and store unknown extra fields without validation errors?

**A.** I haven't thought about that. Your call.

**Q54.** Should the on-disk data format carry a schema version for later migrations, and should the API be documented or versioned so screen builders can rely on it (e.g. additions beyond the contract listed in a separate API.md, with additive reply fields acceptable)?

**A.** That's up to you.
