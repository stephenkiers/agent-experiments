# Questions put to the client, and the client's answers

**Q1.** When someone drops out of a full trip and people are waiting, should the first person on the waiting list automatically get the place and an email, or should an organiser decide (or the person be offered it and have to accept)?

**A.** The first person waiting gets it automatically and is emailed. It's fair, and it's no work for the organiser.

**Q2.** Is there anything that must never happen (e.g. overbooking, a missed email, an unfair waiting-list order) or anything else that would make you call this wrong that I haven't covered? For example, if two people sign up for the last place at the same instant, should only one get it and the other wait?

**A.** On the general question: nothing comes to mind. Ask me about anything specific. On two people asking at once: exactly one gets the last place and the other waits, and a sign-up that was confirmed must survive the server being killed. A double-booked seat or a lost sign-up strands someone.

**Q3.** If an organiser raises the number of places on a trip, should waiting people be promoted automatically, in order, and emailed?

**A.** Yes. They move up by the normal rules, in order, and each one is emailed.

**Q4.** If an organiser lowers the number of places below the number already going, should the change be refused, should the most recent sign-ups be moved to the waiting list (with emails), or should everyone keep their place?

**A.** Everyone keeps their place. The trip is over-full and takes no more sign-ups, and the organiser sorts it out. The tool doesn't throw anyone off a trip by itself.

**Q5.** When a trip is cancelled, should everyone going or waiting be emailed, and should reminders stop and signups/dropouts be refused? Can a cancelled trip be edited or un-cancelled, and is cancelling an already-cancelled trip harmless?

**A.** Yes, everyone signed up or waiting is emailed. The trip stays in the list marked `cancelled: true`, because a trip that vanishes makes people phone. On reminders, sign-ups, editing, un-cancelling and cancelling twice: I haven't thought about that. Your call.

**Q6.** When an organiser changes a trip's start time, should going and waiting people be emailed, and should the reminder move to the new time (and be sent again if it was already sent)? Are there any other changes that must trigger an email to a member?

**A.** On changing the start time: I haven't thought about that. Your call. On other changes: nothing comes to mind. Ask me about anything specific.

**Q7.** How long before the trip should the reminder be sent (e.g. 24 or 48 hours), is it sent only once, and should it go only to people with a place or also to those on the waiting list? Should organisers be able to change the lead time without a code change?

**A.** One reminder, 2 days before at 09:00 club time, sent once, and only to people with a place. It should say how to drop out. Two days leaves time to fill a freed place before the last-24-hours rule starts. Yes, it's a setting: `reminder_days` and `reminder_hour` in `DATA_DIR/config.json`.

**Q8.** If someone signs up for or is promoted onto a trip that starts sooner than the reminder lead time, should they get a reminder immediately or none?

**A.** If they get a place after the reminder time has passed, send them the reminder at once, one time.

**Q9.** Should reminders and other emails that are not yet sent still go out exactly once (never lost, never duplicated) after a server restart, and if the server was down when a reminder was due, should it still be sent when it comes back, and how late is still worth sending?

**A.** Each reminder goes out exactly once, even across a restart or if the clock has gone past the reminder time. How late it is still worth sending: I haven't thought about that. Your call.

**Q10.** How long should a login link stay valid, can it be used more than once, and how long should a session last before the member has to log in again?

**A.** The link works for 7 days and can be used more than once. Staying logged in lasts 90 days. Members open mail days late and click twice, and nothing here is worth stealing.

**Q11.** Should POST /login/request for an unknown or deleted email still answer 200 identically and send nothing, so strangers can't discover who is a member? Should there be a limit on how many login emails can be requested per address in a period?

**A.** Yes, the same reply whether or not the address belongs to a member, with the same status and body. Otherwise anyone can find out who is in the club. And yes, at most 3 login links per address per hour, counting addresses that aren't members too. That stops someone filling a member's inbox.

**Q12.** When an organiser deletes a member, should their places and waiting-list spots be released (promoting and emailing the people behind them), their sessions and login links stop working immediately, and should the member get an email?

**A.** They aren't deleted. They're switched off, so they can't log in. Their places on future trips are freed and passed on by the normal rules, with emails to whoever moves up. The removed member gets no mail.

**Q13.** When a member is deleted, should their past signups and history be erased entirely (privacy) or kept for the record under their name?

**A.** Kept. The member is switched off, not deleted, and past trips still show them. The club wants its trip history.

**Q14.** Can a member see other members' names, phone numbers or email addresses anywhere (e.g. who is going on a trip), or only organisers, with members seeing only counts?

**A.** A member who has a place sees the others going as first name and initial, like a `going` list of `{"name": "Mary O."}`. Full names and phone numbers are for organisers only. A member without a place sees only how many are going. Phone numbers must not get around.

**Q15.** Can a member sign up after the trip's start time has passed, and can they drop out at any time, or is there a cut-off (e.g. blocked or flagged to organisers if they drop out close to the start)?

**A.** No, nobody can sign up once the trip has started. On a cut-off for dropping out close to the start: I haven't thought about that. Your call.

**Q16.** If a member signs up twice for the same trip (or the client retries), or signs up while already waiting, should that be an error (e.g. 409) or just return their current status with 200?

**A.** Just return their current state with a 200. Same place, and if they're waiting, the same position. They click twice, and an error makes them phone.

**Q17.** If a member drops out of a trip they are neither going to nor waiting for, should that be an error (404/409) or a harmless success?

**A.** A harmless success that returns their current state. An error just makes them phone.

**Q18.** When a person on the waiting list drops out, should the positions of those behind them shift up, and should they be emailed about their new position?

**A.** Yes, the people behind them move up, with no gaps in the order. Emailing them about their new position: I haven't thought about that. Your call.

**Q19.** Should past and cancelled trips still appear in GET /trips (and marked as such)?

**A.** Past trips are left out unless someone asks for them. Cancelled trips stay in the list, marked `cancelled: true`.

**Q20.** Can an organiser create other organisers (POST /members with organiser true), promote or demote existing members, and can organisers be deleted, including the first or last remaining one or themselves?

**A.** I haven't thought about that. Your call.

**Q21.** Can organisers also sign up for trips as participants?

**A.** I haven't thought about that. Your call.

**Q22.** Should organisers be able to sign members up for or remove them from a trip on the member's behalf, or only view who is coming?

**A.** Yes, an organiser can sign a member up or drop them out on their behalf by passing `member_id`, and the member is emailed. Some members phone.

**Q23.** Should duplicate member emails be refused (e.g. 409), and is email matching case-insensitive?

**A.** Yes. Every member has their own address, and a second member with the same address is refused. Addresses are compared ignoring case and spaces.

**Q24.** Which input validation is wanted: limits on places (zero, negative, non-integer, maximum), starts_at in the past when creating or editing a trip, and a missing title, all refused with 4xx?

**A.** I haven't thought about that. Your call.

**Q25.** Should members be able to sign up for two trips that overlap or start at the same time, and is there any limit on how many trips a member can hold places on?

**A.** I haven't thought about that. Your call.

**Q26.** Should members get emails confirming their own signup, dropout and waiting-list joins, or only for changes they didn't cause (promotion, cancellation, time change, removal)?

**A.** I haven't thought about that. Your call.

**Q27.** Should the email text address people by name and include trip title, date and time, and in which timezone (UTC, or a club timezone)?

**A.** Every time is in the club's own time zone, set once as `timezone` in the config. Everyone is in one place, so 9:00 must mean 9:00. On the rest of the wording: I haven't thought about that. Your call.

**Q28.** Should members see their own signup status per trip (e.g. a my_status field on trips) as an extra field?

**A.** Yes. Call it `me`, with a status of going, waiting, offered or none, plus their `position` when they're waiting. They aren't shown how long the waiting list is or who is on it.

**Q29.** Should organisers be able to see members' email addresses and the full member list (a GET /members), organisers only?

**A.** I haven't thought about that. Your call.

**Q30.** Should a member be able to update their own name or phone, or is that organiser-only?

**A.** I haven't thought about that. Your call.

**Q31.** Should a non-organiser calling organiser endpoints get 403 and a missing or invalid session get 401?

**A.** I haven't thought about that. Your call.

**Q32.** Is it okay that a new login doesn't end older sessions?

**A.** I haven't thought about that. Your call.

**Q33.** Must all members, trips, signups, waiting lists, sessions and pending reminders survive a server restart (stored as files under DATA_DIR)? Will it run as a single server process on one machine, or could it run as several copies?

**A.** A sign-up that was confirmed must survive the server being killed. How you store things and how many copies run is up to you.

**Q34.** Should the club keep an audit history of who signed up, dropped out or was promoted and when, and for how long? How long should sent emails in the outbox and old or cancelled trips be kept before cleanup, if ever?

**A.** I haven't thought about that. Your call.

**Q35.** Where will real email be sent from later, and should mail sending be a single replaceable piece so swapping the outbox files for a real mail service is a small change?

**A.** Yes, it should be swappable by a setting with no change to the rest. `MAIL_SENDER` names a Python module with `send(message)`, and the default writes to the outbox. The club will move to a mail service later.

**Q36.** Will the front end be served from a different web address, so the server must allow cross-origin requests (CORS)? If so, from which address?

**A.** That's up to you.

**Q37.** Should settings (reminder lead time, link expiry, sender name, club web address in login links) be read from environment variables or a config file, and are my chosen defaults acceptable?

**A.** The club's values go in `DATA_DIR/config.json`, not in code. The numbers will be argued about at the next committee meeting.

**Q38.** How should backups work: is it enough that everything lives under DATA_DIR so the folder can be copied, or do you want a built-in export of members and trips?

**A.** A built-in export. An organiser can take everything out as one JSON file with `GET /export`, and a new server started with `IMPORT_FILE` loads it. The club must be able to leave.

**Q39.** What should be logged for operators (requests, errors, emails sent), and is standard output fine?

**A.** That's up to you.

**Q40.** Should data be stored in a versioned format so later changes (e.g. new fields such as location or cost) can migrate existing data without loss?

**A.** That's up to you.

**Q41.** Your reminder answer mentions a "last-24-hours rule". What exactly is it, and who does it apply to (members, organisers, or both)? Does it limit signing up, dropping out or waiting-list promotion? Separately, can a member drop out close to the start or after the trip has started, does that free a place and promote the next person, and should organisers be emailed about late dropouts (for example within 24 hours of the start)?

**A.** In the last 24 hours before a trip, a freed place isn't handed out automatically. Everyone waiting is emailed, and the first to accept gets it. Someone moved up an hour before may never see the email, and the seat goes empty. It doesn't stop anyone signing up or dropping out; it only changes how a freed place is filled. The hours are `late_window_hours` in the config. A member can drop out close to the start, and the place is filled by that rule. Once the trip has started, dropping out is refused with a plain message saying the trip has started, and they still show as going. On emailing organisers about late drop-outs: I haven't thought about that. Your call.

**Q42.** The `me` status can be "offered", but freed places are given automatically with no acceptance step. Is there any case where a place is offered and must be accepted (and if so, how long does the person have before it passes to the next in line)? Or should I drop it and use only going, waiting and none?

**A.** Keep it. In the last 24 hours a freed place is offered to everyone waiting at once, so it doesn't pass down the line one person at a time. The first to accept with `POST /trips/{id}/accept` and `{}` gets it, and that answers 200 `{"status": "going"}`.

**Q43.** Are there cases where a waiting person should not be promoted automatically, for example the trip starts within hours, or they are already going on another trip at the same time?

**A.** Yes, when the trip starts within 24 hours. Then everyone waiting is emailed and the first to accept gets the place, because someone moved up at the last minute may never see it. On clashing with another trip at the same time: I haven't thought about that. Your call.

**Q44.** When an organiser signs a member up with member_id on a full trip, should the member join the waiting list as usual, or may the organiser force them in over the limit? Can an organiser sign someone up after the trip has started, to fix records, or does the same rule as for members apply?

**A.** On forcing someone in over the limit: I haven't thought about that. Your call. After the start, the same rule applies to organisers: nobody joins a trip part-way.

**Q45.** When a trip is cancelled, should further sign-ups, dropouts and edits be refused with a 4xx error? Is cancellation permanent (no un-cancel), and is cancelling twice a harmless 200 with no repeat emails?

**A.** I haven't thought about that. Your call.

**Q46.** When an organiser changes a trip's start time, should going and waiting people be emailed? Should the reminder move to the new time (and be re-sent if already sent)? May the start time be moved into the past?

**A.** I haven't thought about that. Your call.

**Q47.** Can an organiser also be a participant who signs up for trips and appears in going lists, or are organisers admin-only? May organisers create, promote and demote other organisers, and may an organiser be switched off, including themselves, the last remaining one, or the first one (ORGANISER_EMAIL)? My default: yes to creating and promoting, but refuse switching off or demoting the last active organiser.

**A.** I haven't thought about that. Your call.

**Q48.** After a member is switched off, can they be switched back on, and can their email address be reused for a new member? Should their pending login links and sessions stop working immediately? My default: re-activation allowed, email not reusable, links and sessions revoked at once.

**A.** Yes, once switched off they can't log in. The address can't go to a new member, because every member has their own address and a second member with the same one is refused. On switching them back on: I haven't thought about that. Your call.

**Q49.** Should organisers get an organiser-only `GET /members` endpoint (with emails, phones, and whether each member is an organiser or switched off)? Who may see member email addresses: organisers only via that endpoint, and not in trip going lists or to other members? Can a member edit their own name or phone, or is that organiser-only? Should organisers see a member's trip history? My default: organisers see name and phone only on trips, email only via GET /members, no per-member history, and profile edits organiser-only.

**A.** Other members only ever see first name and initial, like "Mary O.", and only if they have a place themselves, because phone numbers must not get around. On a `GET /members`, profile edits and per-member history: I haven't thought about that. Your call.

**Q50.** Which emails should be sent? Should members be emailed to confirm their own sign-up, dropout or waiting-list join, and should people behind on the waiting list be emailed when their position moves up without a promotion? Should sign-up, dropout, promotion and cancellation emails use plain stable wording and a subject per `kind` (for example `promoted`, `cancelled`, `removed`) so a later mail service or templates can key off it? My default: confirm own actions yes, position-shift emails no.

**A.** On confirming a member's own actions and on position-shift emails: I haven't thought about that. Your call. On wording: each kind of mail gets its own plain-text file under `templates/` beside `server.py`, read at start, so the secretary can reword it without touching code.

**Q51.** If the server was down when a reminder was due, should it still be sent any time before the trip starts, and dropped once the trip has started? When the committee changes `reminder_days` (or other config), should reminders already scheduled for future trips move, and should config changes apply while running or only after a restart?

**A.** On how late a missed reminder is still worth sending, and on moving reminders already scheduled: I haven't thought about that. Your call. The config is read at start, so a change takes effect after a restart.

**Q52.** What is the club's time zone (for example Europe/London), and what web address should login links use? Should the contract's https://club.example/login become a `club_url` setting in config.json?

**A.** It's a setting, `timezone` in `config.json`, an IANA name, and `Europe/London` if it's left out. On the web address for login links: I haven't thought about that. Your call.

**Q53.** If `DATA_DIR/config.json` is missing or a value is left out, should I fall back to defaults (2 days, 09:00, 7-day links, 90-day sessions, 3 login emails per hour) or refuse to start?

**A.** Fall back to the defaults. Every key in `config.json` is optional.

**Q54.** If the server starts with `IMPORT_FILE` set but `DATA_DIR` already holds data (for example after a restart with the setting left in), should it ignore the import, refuse to start, or overwrite? Should the import run only once, on a fresh start? Should `GET /export` include everything (members with emails and phones, switched-off members, trips, sign-ups, waiting order, which reminders were already sent, and any activity history) but leave out sessions and login links?

**A.** On an import with data already there: I haven't thought about that. Your call. The export has to be everything, so the club can leave whole, and that includes the organiser log and the failed mail. On sessions and login links: your call.

**Q55.** Operational choices, with my defaults: (a) single-process file store with a `schema_version`, a second copy on the same DATA_DIR unsupported; (b) refuse to start with a clear error if a data file is damaged or has a newer schema; (c) keep a history of sign-ups, dropouts and promotions indefinitely; (d) auto-delete expired login links and sessions, keep outbox files forever; (e) failed `MAIL_SENDER` sends are retried later rather than dropped; (f) one stdout log line per request and per email, with no phone numbers or tokens and emails only in outbox files; (g) `/health` may include version, schema version and unsent-email count; (h) CORS allows a single `cors_origin` from config.json, with no CORS headers if unset; (i) is there a maximum waiting-list length or number of places per trip to enforce?

**A.** (a), (f), (g) and (h): that's up to you. (b), (c), (d) and (i): I haven't thought about that. Your call. (e): if a send fails, the action still succeeds. The failed mail is kept and organisers can list it with `GET /mail/failures`, so a sign-up isn't lost because the mail service is down. Whether to retry it is your call.
