# Questions put to the client, and the client's answers

**Q1.** When a member drops out of a full trip and people are waiting, should the first person on the waiting list be promoted automatically and immediately (with an email), or should they be offered the place with a time limit, or should an organiser approve it?

**A.** Automatically and straight away. The first person waiting gets the place and is emailed. It's fair, and it's no work for the organiser.

**Q2.** When an organiser increases a trip's places, should waiting people be promoted automatically in order, with emails?

**A.** Yes. They move up by the normal rules, in order, and each one is emailed.

**Q3.** When an organiser reduces a trip's places below the number already going, should existing sign-ups stay and only new ones be blocked, should the change be refused, or should the extra people (latest sign-ups first) move to the top of the waiting list with an email?

**A.** Nobody is removed. The trip is over-full, it takes no more sign-ups, and the organiser sorts it out. A drop-out moves nobody up until it's below the new number. The tool doesn't throw anyone off a trip by itself.

**Q4.** Should sign-up and drop-out be refused (with a 4xx error) for trips that have already started or been cancelled, and should GET /trips list past trips or only upcoming ones?

**A.** Yes, once a trip has started nobody can sign up, and dropping out is refused with a plain `message` saying the trip has started. They still show as going. I haven't thought about cancelled trips, so that's your call. `GET /trips` shows upcoming trips only, soonest first, and past trips only if asked for.

**Q5.** When a trip is cancelled, should everyone going or waiting get a cancellation email, and should the trip stay visible in GET /trips with a status field or be hidden?

**A.** Yes, everyone going or waiting gets an email. The trip stays in the list with `"cancelled": true`, because a trip that vanishes makes people phone.

**Q6.** When an organiser deletes a member, should they be removed from all upcoming trips (freeing places and promoting waiting people), have their sessions and login links ended immediately, and be emailed? Should their past history be kept (soft delete) or their personal data erased?

**A.** Switch them off, don't delete them. They can't log in, and their places on future trips are freed and passed on to whoever's waiting. Past trips still show them, because the club wants its history. They don't get an email.

**Q7.** When an organiser changes a trip's start time, should going and waiting people be emailed about the change, and should the reminder be rescheduled (and re-sent) for the new time?

**A.** I haven't thought about that. Your call.

**Q8.** How long before a trip should the reminder be sent (e.g. 24 or 48 hours), should it go only to people going and not those waiting, and should the timing be configurable (e.g. several reminders, per club or per trip)?

**A.** One reminder, two days before at 09:00 club time, and it says how to drop out. It goes only to people with a place. Two days leaves time to fill a freed seat. The days and hour go in `DATA_DIR/config.json` as `reminder_days` and `reminder_hour`, set for the whole club, not per trip.

**Q9.** If a trip is created or moved to start less than the reminder lead time away, or the server was down or the clock jumped past a reminder time, should the reminder still be sent late (all missed ones, or only for trips not yet started), or be skipped?

**A.** If the server was down or the clock jumped, each reminder still goes out exactly once, never twice and never skipped. A trip created or moved late I haven't thought about. Your call.

**Q10.** If someone joins the going list after the reminder time has passed (a late sign-up or a promotion from the waiting list), should they get a reminder immediately, a normal confirmation only, or nothing?

**A.** Send them the reminder at once, one time.

**Q11.** If the server restarts or crashes mid-run, what must survive (sign-ups, waiting lists, sessions, login tokens, sent and pending reminders), and may a reminder be missed or sent twice around a restart?

**A.** A sign-up that was confirmed must survive the server being killed, and so must the waiting order. Each reminder is sent exactly once, never missed and never twice. The rest I haven't thought about, so that's your call.

**Q12.** How long should a login link stay valid (e.g. 15 minutes), and should each link work only once?

**A.** Seven days, and it can be used more than once. Members open mail days late and click twice, and nothing here is worth stealing.

**Q13.** When someone requests a login link for an email that is not a member, should the service reply 200 and send nothing (so outsiders can't discover who is a member), or return an error?

**A.** The same reply either way, same status and same body, and nothing is sent to a non-member. Otherwise anyone could find out who's in the club.

**Q14.** How long should a session stay valid (e.g. 30 days, until logout, or until idle for some time)?

**A.** Ninety days.

**Q15.** Should members see their own status on each trip (going, waiting and position, or not signed up, e.g. a my_status field), and should non-organisers see only counts and not other members' names, phones or emails?

**A.** Yes. A member sees their own state in a `me` field: `going`, `waiting` with their `position`, `offered`, or `none`. A member with a place sees the others going as first name and initial, like `{"name": "Mary O."}` in `going`. A member without a place sees only how many are going. Phone numbers and full names are for organisers only.

**Q16.** Is a trip's places_taken just the count of people going (not waiting), may places be 0, and should ordinary members also see extra counts such as waiting count and free places?

**A.** It counts seats held by people going, not waiting, and a booking with a guest counts as 2 in `places_taken`. Ordinary members don't see how long the waiting list is. I haven't thought about places being 0, so that's your call.

**Q17.** Can an organiser make other members organisers or remove organiser rights (not just the organiser: false set on creation), and may an organiser delete themselves or the last organiser?

**A.** I haven't thought about that. Your call.

**Q18.** If ORGANISER_EMAIL is changed on a later start, should that address be added as an extra organiser, replace the old one, or be ignored because data already exists? How should the club regain organiser rights if the only organiser loses email access?

**A.** I haven't thought about that. Your call.

**Q19.** Should organisers be able to sign a member up to or remove a member from a trip on their behalf, or only members manage their own places?

**A.** Yes, an organiser can sign a member up or drop them out, and the member is emailed. Some members phone. The organiser's call carries `member_id`. A member can't do it for someone else.

**Q20.** Should members be able to update their own name, phone or email, do organisers need to list, search or edit members, and what should happen if an organiser creates a member with an email that already exists (reject with 409)?

**A.** Members changing their own details, and organisers listing or searching members, I haven't thought about, so that's your call. A second member with an address that already exists is refused, because every member has their own address.

**Q21.** Should email addresses be treated case-insensitively when logging in and when checking for duplicates?

**A.** Yes. Addresses are compared ignoring case and spaces, both for logging in and for spotting duplicates.

**Q22.** Should there be a maximum number of places, a limit on how many trips a member can be signed up to at once, or a rule stopping someone joining two overlapping trips?

**A.** I haven't thought about that. Your call.

**Q23.** If a member signs up while already going or waiting, should the service return their current status unchanged (200) rather than an error?

**A.** Yes. It returns 200 and the same state as before, including waiting and position, and no second place is taken. They click twice, and an error makes them phone.

**Q24.** Should there be a cutoff before the trip after which dropping out is not allowed or is flagged to organisers (e.g. no drop-out in the last 24 hours, or a late-drop-out penalty)?

**A.** I haven't thought about that. Your call.

**Q25.** If two people sign up or drop out at the same moment, is it fine for me to serialize requests with a lock so places and the waiting list stay consistent?

**A.** That's up to you.

**Q26.** Which events should trigger an email to a member (sign-up confirmed, moved to waiting, promoted, dropped out, trip cancelled, trip time changed, places reduced, removed as member), should that list be easy to edit, and should organisers also get emails (trip full, late drop-out, daily summary)?

**A.** The one that matters most is that when a place frees up and someone moves off the waiting list, they're emailed. Ask me about specifics.

**Q27.** Besides trip title and time, what should the emails say (club name, contact or reply-to person, instructions, link to the trip page, no other members' names or phones), should they be in one language only, and who writes the wording (me, the club, or editable templates under DATA_DIR)?

**A.** Plain text, and replies go to the trip's contacts as people, not a no-reply address. Each mail file carries `reply_to` as a list of their addresses. The wording lives in one file per kind of mail in a `templates/` folder beside `server.py`, so the secretary can reword it. The language I haven't thought about, so that's your call.

**Q28.** Which time zone is the club in, and should times in emails (e.g. "Sat 3 May, 08:00") be shown in that local time rather than UTC?

**A.** Yes, every time is in the club's own zone, sent and shown, never UTC. It's set once as `timezone` in `config.json`, `Europe/London` if absent, and times are written as 24-hour HH:MM.

**Q29.** Is the login-link address https://club.example fixed, or should it be a setting that can change later (new domain or test site)?

**A.** I haven't thought about that. Your call.

**Q30.** Who or what will pick up the files in DATA_DIR/outbox/ when real sending starts, and will it delete or move them? May I keep my own record of what was sent so a reminder is never re-sent because a file vanished, and is there any retention or size limit for the outbox?

**A.** The outbox is just the default. Sending gets swapped by setting `MAIL_SENDER` to a Python module with `send(message)`, because the club will move to a mail service later. Whatever you do, a reminder goes out exactly once. Retention and size I haven't thought about, so that's your call.

**Q31.** If an email address is wrong or bounces, how will anyone find out, and should the service record the bad address and tell organisers?

**A.** I haven't thought about that. Your call.

**Q32.** Should login requests be rate-limited per email address and per client (e.g. max 5 per hour), and will the service sit behind a proxy or HTTPS front end so the real client address arrives in X-Forwarded-For and should be trusted?

**A.** At most 3 login links per email address per hour, counting addresses that aren't members too, and the reply stays the same. Per client and the proxy question I haven't thought about, so that's your call.

**Q33.** Will the screens run on a different web address from this service, so I need to allow cross-origin (CORS) calls, and from which address(es)?

**A.** I haven't thought about that. Your call.

**Q34.** Are plain JSON files under DATA_DIR (restricted permissions, atomic writes) enough, or do you need encryption at rest, backups or data export, or storage behind a replaceable layer for a possible later move to a database? If the disk is full or unwritable, should changes be refused with an error?

**A.** The storage is up to you. An organiser must be able to take everything out as one file with `GET /export`, and a new server started with `IMPORT_FILE` must come back the same. The club has to be able to leave. Disk full I haven't thought about, so that's your call.

**Q35.** Will the service be updated in place with the same DATA_DIR (so new versions must read old data with no manual migration), and could two copies ever run against the same DATA_DIR so I should refuse to start if one is already running?

**A.** That's up to you.

**Q36.** Do you want an audit history of who signed up, dropped out, created, changed or cancelled trips (and when) under DATA_DIR, without logging tokens or sessions, and should requests and errors be logged to stdout/stderr?

**A.** Yes, for things an organiser does for someone else or to a trip: who, what and when, readable by organisers at `GET /log`. When a member says "I never dropped out", someone has to be able to check. Logging to stdout is up to you.

**Q37.** How long should data about former members and past trips be kept, does the club follow a data-protection law like UK/EU GDPR requiring deletion or export on request, should the service collect anything beyond name, email and phone (emergency contact, medical or dietary notes, and who may see it), and should login tokens be stored only as hashes?

**A.** I haven't thought about that. Your call.

**Q38.** Do organisers need to take attendee lists out of the system (CSV or printable, e.g. for the trip leader or an insurer), or will any other tool such as a spreadsheet or mailing list read this data?

**A.** An organiser can take everything out as one JSON file with `GET /export`. Beyond that I haven't thought about it. Your call.

**Q39.** Which rules and features are likely to change later: other notification channels (SMS, real SMTP, push), login beyond emailed links (passwords, SSO), more roles (trip leaders, read-only committee), more trip fields (location, difficulty, cost, meeting point) and whether unknown extra fields should be stored or rejected, guests or +1 sign-ups, or multiple clubs?

**A.** How mail is sent will change first, since the club will move to a mail service, so that needs to be swappable with `MAIL_SENDER`. Ask me about specifics.

**Q40.** Roughly how many trips and emails per year do you expect, should old trips be archived or hidden from GET /trips after some time, and do the screens need to learn about others' changes by polling or via a last-updated stamp or version on trips?

**A.** Past trips are left out of `GET /trips` unless asked for. The volumes and polling I haven't thought about, so that's your call.

**Q41.** How does a member book with a guest: is it an optional field on the sign-up call such as `guests: 1` (what should it be called, and what is the maximum guests per booking)? Does the guest need a name, can the member add or remove the guest later without losing their place, and does dropping out always release both seats? If only one place is free when someone signs up with a guest, should the booking be refused, the whole booking go on the waiting list, or be accepted over-full?

**A.** Call the field `guest_name` on the sign-up. One guest per trip at most, and the guest is named and takes a place, so the booking counts as 2 in `places_taken`. Partners come along, but more than one crowds members out. Adding or removing a guest later I haven't thought about, so that's your call. Dropping out always frees both seats, because the guest never holds a place alone. If only one place is free, the whole booking goes on the waiting list together.

**Q42.** If the first person on the waiting list needs 2 seats (member plus guest) and only 1 seat is free, should they keep their place at the front and wait (nobody behind them promoted), or should the next person who fits take the seat?

**A.** The next person who fits takes the seat, and the pair stays first in line. An empty seat is worse than a skipped turn.

**Q43.** When an organiser signs a member up on their behalf for a full trip, should the member go on the waiting list like anyone else, or can the organiser force them a place and make the trip over-full?

**A.** They go on the waiting list like anyone else. The organiser's call just carries `member_id`.

**Q44.** Who are a trip's 'contacts' whose addresses go in `reply_to`: all active organisers, specific people set per trip (for example an optional `contacts` list of member ids on POST/PATCH /trips), or the club's own address? And what should `reply_to` hold if a trip has none set?

**A.** Each trip has its own `contacts`, a list of organiser member ids set with `PATCH /trips/{id}`. It starts as the organiser who made the trip, and `reply_to` goes to all of them. If none are left, replies go to the `club_contact` address in `config.json`.

**Q45.** Your answer on what members see mentions an `offered` state, but promotion from the waiting list is automatic and immediate. Is there any case where a place is offered rather than given? If not, I will only ever return `going`, `waiting` or `none`.

**A.** Yes, there is a case. In the last 24 hours before a trip a freed place isn't given automatically, because someone moved up an hour before may never see it. Everyone waiting is emailed, and the first to call `POST /trips/{id}/accept` gets it. The others are told it has gone. Until they accept, they're `offered`.

**Q46.** Should trips accept and store extra fields beyond title, starts_at and places (location, meeting point, difficulty), returning them unchanged so the screens can add fields without server changes, or should unknown fields be rejected?

**A.** I haven't thought about that. Your call.

**Q47.** Should organisers be able to promote other members to organiser or remove organiser rights, with the last remaining active organiser protected from demotion or switch-off? And if ORGANISER_EMAIL differs on a later start, should it be added as an additional organiser (never removing existing ones), or ignored once data exists?

**A.** I haven't thought about either of those. Your call.

**Q48.** When a member is switched off, should their sessions stop working immediately and their pending login links be refused, and may an organiser reactivate them later? Can their email be reused for a new member, or does the address stay taken (reactivate the old member instead)?

**A.** They can't log in once they're switched off. The address stays taken, since a second member with the same address is refused. Reactivating them I haven't thought about, so that's your call.

**Q49.** What may members see and change? My default: members see their own name, phone and email via a profile call and may update only their own name and phone (not email or organiser status); other members' emails are never shown to ordinary members, and only organisers see full names, phones and emails.

**A.** Other members only ever see first name and initial, like "Mary O.", and only if they have a place themselves. Phone numbers and full names are for organisers only. Ask me about specifics.

**Q50.** For MAIL_SENDER, should `send(message)` receive the same dict that would be written to the outbox file (`to`, `subject`, `body`, `kind`, `reply_to`), and if it raises an error should I retry later while still treating the reminder as sent exactly once? Are plain-text templates with `{name}`-style placeholders (for example `templates/reminder.txt`, first line as subject) fine for the secretary to edit?

**A.** Yes, `send(message)` gets the same dict that would have gone to the outbox. If it raises, the action still succeeds and the failed mail is kept, and organisers can list failures at `GET /mail/failures`. A sign-up mustn't be lost because the mail service is down. Retrying I haven't thought about, and the placeholder style is up to you as long as there's one file per kind of mail in `templates/` beside `server.py`.

**Q51.** Should GET /export and GET /log (which hold everyone's phone numbers and emails) be restricted to organisers, with session and login tokens excluded from exports? On IMPORT_FILE, should sessions and login links carry over or should everyone request fresh login links after a restore? Should the audit log also record organiser logins and member switch-offs/reactivations, be kept indefinitely, and never include tokens?

**A.** Yes, both are for organisers only. The export includes the organiser log and the failed mail. Tokens, sessions after a restore, logging logins and switch-offs, and how long the log is kept I haven't thought about, so those are your call.

**Q52.** Should these be settings in config.json: the login-link base URL (`base_url`, default https://club.example) and an allowed cross-origin list (`cors_origins`, empty meaning no CORS headers until you tell me the screens' address)? Should config.json be re-read each time so edits apply without a restart, or only at startup?

**A.** The base URL and CORS I haven't thought about, so that's your call. `config.json` is read at start, not on every request.

**Q53.** Abuse protection and storage: should the server limit request body size (e.g. 64 KB) and number of places (1 to 1000), refusing larger with 4xx? Should login requests also have a per-client cap (e.g. 30 per hour) alongside 3 per hour per address, ignoring X-Forwarded-For? Should login tokens and sessions be stored only as hashes, with data files readable only by the server's user (mode 600)?

**A.** The cap I care about is 3 login links per address per hour, and the reply stays the same. Body size, a limit on places, a per-client cap, hashing tokens and file permissions I haven't thought about. Your call.
