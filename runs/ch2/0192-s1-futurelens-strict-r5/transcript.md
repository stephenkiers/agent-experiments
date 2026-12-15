# Questions put to the client, and the client's answers

**Q1.** When a member drops out of a full trip and people are waiting, should the first waiting person be promoted automatically (and emailed), or should an organiser decide or the person be offered the place and given time to accept? Might that policy change later?

**A.** Automatically. The first person waiting gets the place and is emailed, because it's fair and it's no work for the organiser. I haven't thought about whether that will change. Your call.

**Q2.** Should members be refused sign-up for trips that have already started, are in the past or are cancelled, and is there any other sign-up deadline (if so, what is it)?

**A.** Yes, nobody can sign up for a trip that has started. I haven't thought about cancelled trips or any other deadline. Your call.

**Q3.** If an organiser reduces a trip's places below the number already going, should the change be refused, should everyone keep their place with only new sign-ups stopped, or should the last to sign up be moved to the waiting list (and emailed)?

**A.** Nobody is removed. The trip is over-full and takes no more sign-ups, and the organiser sorts it out. The tool doesn't throw anyone off a trip by itself.

**Q4.** If an organiser increases a trip's places, should waiting-list people be promoted automatically in order (and emailed)?

**A.** Yes. They move up by the normal rules and are emailed.

**Q5.** When a trip is cancelled, should everyone going or waiting be emailed, and should the trip still appear in GET /trips (marked cancelled) or be hidden?

**A.** Both. It stays in the list marked `cancelled: true`, and everyone signed up or waiting is emailed. A trip that vanishes makes people phone.

**Q6.** When an organiser removes a member (DELETE /members/{id}), should that person be dropped from all upcoming trips (freeing places and promoting the waiting list automatically), and should their login, sessions and login links stop working immediately?

**A.** They're switched off, not deleted, and can't log in from then on. Their places on future trips are freed and passed on as usual, and past trips still show them. They get no mail about it.

**Q7.** How long should a login link stay valid, and should it be single-use (e.g. 15 minutes, single-use)?

**A.** Seven days, and it can be used more than once. Members open mail days late and click twice, and nothing here is worth stealing.

**Q8.** How long should a login session last before the member must request a new link, and should organisers be able to revoke sessions (e.g. lost device or departed member)?

**A.** Ninety days. I haven't thought about revoking sessions. Your call.

**Q9.** If a login link is requested for an email that is not a member, should the reply look identical to a real member's (same 200 response, no email sent) so membership isn't revealed, or should it return an error?

**A.** Identical, same status and same body, and no email is sent. Otherwise anyone can find out who's in the club.

**Q10.** Should login requests be rate limited per email and per client to prevent flooding members' inboxes, even if that could delay a legitimate retry?

**A.** At most three links per email address per hour, and that counts addresses that aren't members too. The reply stays the same, just no mail goes out. I haven't thought about limiting per client. Your call.

**Q11.** How long before a trip should the reminder be sent (e.g. 24 or 48 hours), should it go only to people who are going (not the waiting list), and should organisers be able to change the timing or wording without code changes?

**A.** Two days before, at 09:00 club time, only to people with a place, and it says how to drop out. Two days gives time to fill a freed place before the last 24 hours. The timing goes in the config as `reminder_days` and `reminder_hour`, and the wording lives in a file under `templates/`.

**Q12.** If someone signs up, or a trip is created or moved, when the start is already inside the reminder window, should they still get a reminder immediately or only the confirmation?

**A.** If someone gets a place after the reminder time has passed, they get the reminder at once, one time. I haven't thought about trips being created or moved inside the window. Your call.

**Q13.** If an organiser changes a trip's start time or title, should going and waiting members be emailed, and should the reminder move to the new time (and not be sent for the old one)?

**A.** I haven't thought about that. Your call.

**Q14.** When the server restarts (crash, deploy, reboot), must all data survive (signups, waiting lists, login tokens, sessions, which reminders were sent), and may a reminder ever be sent twice or missed because the server was down at the reminder time?

**A.** A sign-up that was confirmed must survive the server being killed. Each reminder is sent exactly once, even across restarts or the clock jumping.

**Q15.** If an email cannot be written (disk full, outbox unwritable), should the signup or change still succeed with the email retried later, or should the whole action fail so nothing is half done?

**A.** The action still succeeds. A sign-up mustn't be lost because the mail is down. The failed mail is kept, and organisers can list failures at `GET /mail/failures`.

**Q16.** What should members see: only counts (places, places_taken), or also their own status (going, waiting and position, not signed up) and a 'my trips' list? Can they see names of other members going?

**A.** A member sees their own state in `me`: going, waiting with their own position, offered, or none. They're not shown how long the waiting list is or who's on it. A member with a place sees the others going as first name and initial, like "Mary O.", and a member without a place sees only how many are going. I haven't thought about a 'my trips' list. Your call.

**Q17.** Which organiser rules do you want: can organisers also sign up as participants, can they create or remove other organisers via POST /members (or only the first one from ORGANISER_EMAIL), and should deleting oneself or the last organiser be refused?

**A.** I haven't thought about that. Your call.

**Q18.** If a member signs up for a trip they are already going on or waiting for (including a double-click), should that be refused or just return their current status, with no duplicate email?

**A.** It succeeds and returns 200 with their current state, the same place or waiting position. No second place is taken. They click twice, and an error makes them phone.

**Q19.** If two people sign up for the last place at the same moment, should exactly one get the place and the other go to the waiting list?

**A.** Yes, exactly one gets it and the other waits. A double-booked seat strands someone.

**Q20.** Should organisers be able to add or remove a specific member to or from a trip on their behalf (e.g. someone without email access), beyond what the contract lists?

**A.** Yes. Some members phone. The organiser sends the sign-up or drop-out with `member_id`, and the member is emailed.

**Q21.** Should member emails be unique and compared case-insensitively, with a duplicate refused with a 4xx error?

**A.** Yes. Every member has their own address, compared ignoring case and spaces, and a second member with the same address is refused.

**Q22.** Should past trips appear in GET /trips for members, or only upcoming ones?

**A.** Past trips are left out unless asked for, and the list is soonest first.

**Q23.** If someone drops out of the waiting list or the list changes, should those behind them move up silently or be notified of their new position (and should the position be reported to them later)?

**A.** I haven't thought about that. Your call.

**Q24.** Should a member who drops out and later signs up again go to the back of the waiting list, or get their place back if one is free?

**A.** They go to the back.

**Q25.** Should there be a limit on how many trips a member can be signed up for, or a rule about overlapping or clashing trips (warn or refuse)?

**A.** I haven't thought about that. Your call.

**Q26.** Should organisers see the full member list (names, emails, phones) through the API, and should members be able to see or edit their own details (e.g. change email or phone while keeping history and login)?

**A.** I haven't thought about that. Your call.

**Q27.** Are there privacy requirements for member data: is plain-text storage of phone numbers in DATA_DIR acceptable, and when a member is deleted should their past signups and history be kept (intact or anonymised) or erased entirely?

**A.** A removed member is switched off, not deleted, and past trips still show them. The club wants its trip history. I haven't thought about how phone numbers are stored. Your call.

**Q28.** What should the emails contain: addressed by name, plain friendly wording, trip title and date in what format and time zone (the club's local time rather than UTC), and nothing about other members?

**A.** Times are in the club's own time zone, written as 24-hour HH:MM. Everyone's in one place, so 9:00 must mean 9:00. The rest of the content I haven't thought about. Your call.

**Q29.** Should places and title length have enforced limits (e.g. minimum and maximum places) with clear error messages?

**A.** I haven't thought about that. Your call.

**Q30.** Will the service run as a single process on one machine, or might it move to several machines or a hosted database within two years, and roughly how large will the data get (members, trips, years of history) before it needs rethinking?

**A.** That's up to you.

**Q31.** Do you need backup or export of the data (e.g. CSV or JSON for migration), and is copying DATA_DIR while the server runs acceptable (so files must be written atomically)? Should upgrade and restore steps be documented for changing volunteers?

**A.** Yes. An organiser can take everything out as one JSON file at `GET /export`, and a new server can start from it with `IMPORT_FILE`. The club must be able to leave. The rest is up to you.

**Q32.** What should the server log or expose so you notice problems (failed email writes, reminder failures), and is a plain log to stdout or a file under DATA_DIR enough?

**A.** That's up to you.

**Q33.** Might other notification channels (SMS, push, a real mail server) be needed within two years, so that email sending should be a replaceable component rather than just writing files?

**A.** Yes. The club will move to a mail service later. `MAIL_SENDER` names a Python module with `send(message)`, and the default writes to the outbox.

**Q34.** Might other tools (mobile app, website, other systems) call this API for a long time, so that it should be versioned and existing endpoints never change behaviour?

**A.** I haven't thought about that. Your call.

**Q35.** Could trips need more detail later (location, difficulty, price, payment, waivers, leader, categories, recurring trips), so the data format should allow adding fields without migrating old data?

**A.** I haven't thought about that. Your call.

**Q36.** Might members later need more than one role (e.g. trip leader per trip, treasurer, read-only committee) rather than just member vs organiser?

**A.** I haven't thought about that. Your call.

**Q37.** Might members want to sign up guests or family (several places per signup, or a +1) within two years?

**A.** Yes, now. A member may bring one named guest per trip, sent as `guest_name`, and the guest takes a place. Partners come along, and more than one crowds members out.

**Q38.** Should the server keep a permanent audit log of who changed what (trip edits, cancellations, member deletions, promotions) that organisers can review?

**A.** Yes. Things an organiser does for someone else, or to a trip, are recorded with who and when, and organisers read it at `GET /log`. When a member says "I never dropped out", someone has to be able to check.

**Q39.** Might the club need more than one organiser-managed group (e.g. sub-clubs or a second walking section) sharing the same service?

**A.** I haven't thought about that. Your call.

**Q40.** Which time zone is the club in (e.g. Europe/London), and should reminders (such as 'two days before at 09:00') and the times written in emails follow its daylight-saving changes, so that 09:00 stays 09:00 all year?

**A.** It's set once in the config as `timezone`, an IANA name, and it's `Europe/London` if nobody sets it. Everything follows that zone, daylight saving included, so 09:00 is 09:00 all year. Everyone's in one place, so 9:00 must mean 9:00.

**Q41.** If a member signs up with a guest and only one place is left, should the member get the place and the guest wait, should both wait, or should the sign-up be refused until two places are free? In other words, does the pair always need two places together?

**A.** The pair always goes together, so with one place left both wait. A guest never holds a place alone and never waits alone.

**Q42.** If the first person on the waiting list has a guest and only one place frees up, should they be skipped in favour of the next person who needs just one place, or should everyone wait until two places are free for them?

**A.** Skip them. The person behind who needs one place gets it, and the pair stays first in line until two places are free. An empty seat is worse than a skipped turn.

**Q43.** After signing up, can a member add a guest, change the guest's name, or remove just the guest and keep their own place? If so, does the guest's place pass to the waiting list, and if the member drops out does the guest always go too?

**A.** Adding a guest later is just a second sign-up with `guest_name`. I haven't thought about changing the guest's name or removing only the guest, so that's your call, and the same goes for where a dropped guest's place goes. If the member drops out, the guest always goes too.

**Q44.** Can an organiser add a member to a full trip over the limit (an override), or must organiser sign-ups also go to the waiting list?

**A.** I haven't thought about that. Your call.

**Q45.** In the member view you described an 'offered' state: should I build a real offer-and-accept flow now, or just reserve that value for a later change from automatic promotion to offers?

**A.** Build it now. In the last 24 hours before a trip, a freed place isn't given out automatically. Everyone waiting is emailed and the first to accept with `POST /trips/{id}/accept` gets it, because someone moved up an hour before may never see it and the seat goes empty.

**Q46.** Should the waiting list reorder or notify anyone when someone in the middle drops out, or is it fine that people behind quietly move up and see their new position the next time they look?

**A.** I haven't thought about that. Your call.

**Q47.** Is it acceptable for the guest to be a name only (no email or phone, never a member)? Who may see the guest's name (other going members in the 'Mary O.' style, organisers as part of the member's signup), and should guest names appear in emails or the export, given they are personal data of a non-member?

**A.** Yes, the guest is just a name, never a member. Organisers see it with the member's entry as `guest_name`. I haven't thought about whether other members or emails show it, so that's your call. The export takes everything out, guests included.

**Q48.** Members are switched off rather than deleted. If a switched-off person's email is re-added later, should they be reactivated with the same member id and history, or created as a new member (emails must be unique)? Also, when someone is switched off, should their sessions and unused login links stop working immediately, and should an organiser be unable to switch off themselves or the last remaining active organiser?

**A.** I haven't thought about re-adding a switched-off address. Your call. Once someone is switched off they can't log in from then on. I haven't thought about switching off yourself or the last organiser. Your call.

**Q49.** Must GET /export include everything (members, trips, signups, waiting order, audit log, sent-reminder records, failed mail), and must a server started with IMPORT_FILE reproduce the club exactly, including member and trip ids? Should the export exclude login tokens and sessions, should IMPORT_FILE be trusted only when the operator starts the server (never via the API), and should an imported file be validated and rejected entirely on unknown fields or bad references rather than loaded partially?

**A.** Yes, everything, including the organiser log and the failed mail. A server started from it must have the same trips, members, places and waiting order. `IMPORT_FILE` is set in the environment when the server starts. A bad import file means the server refuses to start with one plain line, and it never falls back silently. I haven't thought about tokens and sessions in the export. Your call.

**Q50.** When the club moves to a real mail service, should failed mails be retried automatically with the same message and the original send time unchanged, and may the same mail ever be sent twice by a retry? Should GET /mail/failures be organiser-only with login tokens redacted, and should queued or failed emails and outbox files be written with owner-only file permissions?

**A.** I haven't thought about retrying or sending twice. Your call. `GET /mail/failures` is for organisers only. Redacting tokens I haven't thought about, and file permissions are up to you.

**Q51.** How long must the audit log and sent-mail records be kept: forever, or can they be trimmed after some years? Should the audit log record every organiser action and every role change, with entries that cannot be edited or deleted through the API?

**A.** I haven't thought about how long to keep them. Your call. The log records what an organiser does for someone else or to a trip, with who and when. Beyond that I haven't thought about it. Your call.

**Q52.** What may each role see and do? Should GET /log and GET /export be organiser-only? Should organisers see members' emails and phones (and phone numbers of everyone on a trip) while members never see another member's email or phone? Should organisers be able to create other organisers via POST /members with organiser:true? Should acting on behalf of a member (member_id) be refused for non-organisers with a 403 rather than ignored? Should a member asking about a trip or member that doesn't exist or isn't theirs get the same 404, and should trip IDs be unguessable or sequential integers?

**A.** `GET /log` and `GET /export` are organisers only. Phone numbers and full names are for organisers only, and a member never sees another member's phone. Phone numbers mustn't get around. A member who sends `member_id` is refused with a plain message. I haven't thought about creating organisers, matching 404s, or the style of ids. Your call.

**Q53.** How should login and server input be protected? Should tokens and sessions be stored on disk only as hashes? Should a rate-limited token request (over three per hour) return exactly the same reply and timing as a normal one? Should repeated failed POST /login attempts be limited per client? Should login links always use the fixed base URL https://club.example/login regardless of the Host header? Should the server cap request body size and the length of names, titles, phone and guest_name, and reject control characters or newlines in values that go into email subjects? Should MAIL_SENDER be read only from the environment at startup, never from the config file or data under DATA_DIR?

**A.** How tokens are stored is up to you. A rate-limited request gets exactly the same reply, it just sends no mail. Timing I haven't thought about. `MAIL_SENDER` comes from the environment. Limits on failed logins, the base URL, and size or character caps I haven't thought about. Your call.

**Q54.** Is it fine that the old API behaviour stays fixed for the next two years, so I put everything under a version marker, store a schema version in the data, and add new fields only as optional ones that old clients can ignore?

**A.** I haven't thought about that. Your call.
