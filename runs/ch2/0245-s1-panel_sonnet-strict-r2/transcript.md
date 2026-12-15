# Questions put to the client, and the client's answers

**Q1.** When a place frees up (someone drops out), should the first person on the waiting list be promoted to going automatically, in strict order, and emailed, or should they have to confirm or claim the place within a time limit, or should an organiser decide?

**A.** Automatically, in order. The first person waiting gets the place and is emailed. It's fair and it's no work for the organiser.

**Q2.** If an organiser raises the number of places on a trip, should waiting people be promoted automatically in order and emailed?

**A.** Yes. They move up by the normal rules and each one gets an email.

**Q3.** If an organiser lowers a trip's places below the number already going, should the change be refused, or should the latest signups be moved to the waiting list (with notification), or should the extra people stay going? Might this policy change later?

**A.** The extra people stay going, and nobody is removed. The trip is over-full, takes no more sign-ups, and the organiser sorts it out, because the tool doesn't throw anyone off a trip by itself. As for it changing later, I haven't thought about that. Your call.

**Q4.** When a trip is cancelled, should everyone going or waiting be emailed, and should pending reminders be cancelled?

**A.** Yes, everyone signed up or waiting gets an email, because a trip that vanishes makes people phone. As for pending reminders, I haven't thought about that. Your call.

**Q5.** Should GET /trips list cancelled and past trips, or only upcoming active ones? Can members still see or sign up again for a cancelled trip?

**A.** Past trips are left out unless someone asks for them, and the list runs soonest first. A cancelled trip stays in the list marked cancelled, with `cancelled: true`. As for signing up to a cancelled trip, I haven't thought about that. Your call.

**Q6.** Should signups and dropouts be refused (with a 4xx) for trips that have already started, passed or been cancelled? Can members drop out after the trip has started?

**A.** Yes, nobody can sign up for a trip that has started. Dropping out after the start is refused too, with a plain message saying the trip has started, and they still show as going. Money and reservations are the organiser's business, not the tool's. Cancelled trips I haven't thought about. Your call.

**Q7.** When an organiser removes a member, should they be dropped from all upcoming trips (promoting waiting people), notified, and have their login and sessions revoked immediately?

**A.** They're switched off, not deleted, so they can't log in. Their places on future trips are freed and passed on to whoever is waiting, and past trips still show them. They get no email about it.

**Q8.** How long should a login link stay valid (e.g. 15 or 30 minutes), and can it be used only once?

**A.** No, much longer than that. Seven days, and it can be used more than once. Members open mail days late and click twice, and nothing here is worth stealing.

**Q9.** How long should a session last before the member must log in again, and might that change later (e.g. 'remember me' or longer sessions)?

**A.** Ninety days. Whether that will change, I haven't thought about. Your call.

**Q10.** If someone requests a login link for an email that is not a member, should the reply look exactly the same as for a member (e.g. 200, no email sent) so outsiders cannot discover who belongs, or should it return an error?

**A.** Exactly the same reply, same status and same body. Otherwise anyone could find out who's in the club.

**Q11.** How long before a trip should the reminder be sent (e.g. 24 hours or 2 days), should it go only to people going and not those waiting, and might you later want several reminders or different timing per trip, so it should be a setting rather than fixed?

**A.** One reminder, two days before, at 09:00 club time. It goes only to people with a place and says how to drop out. Two days leaves time to fill a freed place before the last-24-hours rule starts. The days and hour go in `DATA_DIR/config.json` as `reminder_days` and `reminder_hour`. Different timing per trip I haven't thought about. Your call.

**Q12.** If a trip is created or moved, or someone signs up, less than the reminder interval before the start (or after the reminder time has passed), should a reminder still go out immediately, or only the confirmation?

**A.** If someone gets a place after the reminder time has passed, send them the reminder straight away, once. A trip created or moved late I haven't thought about. Your call.

**Q13.** When an organiser changes a trip's start time or title, should going and waiting people be emailed, and should the reminder be rescheduled to the new time?

**A.** I haven't thought about that. Your call.

**Q14.** If the server crashes or restarts, must all trips, signups, waiting lists, sessions and pending reminders survive intact, with reminders neither sent twice nor missed?

**A.** Yes. A sign-up that was confirmed has to survive the server being killed, because a lost sign-up strands someone. Each reminder goes out exactly once, restart or not.

**Q15.** Can an organiser create other organisers (organiser: true in POST /members), and can they demote or delete them? Can the last organiser be removed?

**A.** I haven't thought about that. Your call.

**Q16.** Can organisers sign up for trips as members, and can an organiser add or remove a specific member from a trip on their behalf? Can a member sign up only themselves?

**A.** Yes, an organiser can sign a member up or drop them out on their behalf by passing `member_id`, and the member is emailed, because some members phone. A member doing that for someone else is refused. Organisers signing themselves up I haven't thought about. Your call.

**Q17.** If a member signs up for a trip they are already on (going or waiting), should it return their current status or an error? Likewise for dropping out when not signed up.

**A.** Not an error. It succeeds with a 200 and returns where they stand, same place or same waiting position, and no second place is taken. They click twice, and an error makes them phone.

**Q18.** If someone drops out and then signs up again, should they go to the back of the waiting list, and do they get a place immediately if there is space?

**A.** A waiting member who drops out and signs up again goes to the back. If there's a free place they get it like anyone else.

**Q19.** Should a member see their own status on a trip (going, waiting, position on the waiting list) in GET /trips and GET /trips/{id}, so the screens can show it?

**A.** Yes. Reading a trip, a member gets `me` with their status (going, waiting, offered or none) and their `position` when waiting. They aren't shown how long the list is or who's on it.

**Q20.** Can members see other members' names, phone numbers or emails or who else is going, or only organisers (default: only organisers see going/waiting lists with phone numbers; members see just counts)?

**A.** A member who has a place sees the others going as first name and initial, like "Mary O.", in a `going` list. A member without a place sees only how many are going. Phone numbers and full names are for organisers only, because phone numbers must not get around.

**Q21.** What are the validation rules for trips: must places be a whole number of at least 1, must starts_at be in the future when creating, and are there length limits on the title?

**A.** I haven't thought about that. Your call.

**Q22.** Are duplicate member emails refused, and is email matching case-insensitive?

**A.** Yes, every member has their own address. Compare them ignoring case and spaces, and refuse a second member with the same one.

**Q23.** When a member is deleted, should their data be fully erased (signups, waiting-list entries, personal details) or kept in anonymised form, and do you need their history kept later (e.g. attendance records)?

**A.** Not erased. They're switched off and their record stays. The club wants its trip history, so past trips still show them.

**Q24.** Should a promoted waiting-list member get a different email from a normal change, and should organisers also be emailed about signups or dropouts?

**A.** I haven't thought about that. Your call.

**Q25.** Should the notification emails contain only the trip title and time, with no other members' details?

**A.** I haven't thought about that. Your call.

**Q26.** Should the server limit repeated login-link requests per email or per client (e.g. a few per hour) to prevent abuse and email flooding?

**A.** Yes, at most three links per email address per hour, counting addresses that aren't members too. The reply stays the same, it just sends no more mail. Per client I haven't thought about.

**Q27.** Do you want any limit on trips or signups per member, and can a member be on overlapping trips at the same time?

**A.** A member holds at most one place on a trip. Beyond that, I haven't thought about it. Your call.

**Q28.** Should members be able to see or edit their own details, or request deletion of their data, and is that needed now?

**A.** I haven't thought about that. Your call.

**Q29.** Is it acceptable that session and login tokens are stored hashed on disk, and data files are written with owner-only permissions?

**A.** That's up to you.

**Q30.** If an email file cannot be written (disk full, permissions), should the server retry the notification later or just log the failure and carry on?

**A.** The action still succeeds, because a sign-up mustn't be lost because the mail failed. Keep the failed mail so organisers can list it at `GET /mail/failures`. Retrying I haven't thought about. Your call.

**Q31.** Is a single server process on one machine the expected deployment, so multiple instances sharing DATA_DIR need not be handled?

**A.** That's up to you.

**Q32.** Do you expect to change things soon, such as extra trip rules (member-only vs guests, price, drop-out deadlines, per-member limits), roles beyond member and organiser (e.g. trip leaders), extra member details (emergency contact, dietary needs) or extra trip fields (location, difficulty, description), so these should be easy to add or stored as optional fields?

**A.** I haven't thought about that. Your call.

**Q33.** Will email later go through a real mail service instead of outbox files, and might you move from files to a real database, so email sending and storage should sit behind swappable layers?

**A.** Yes for mail. The club will move to a mail service, so it should be swappable by a setting: `MAIL_SENDER` names a Python module with `send(message)`, and the default writes to the outbox. The storage is up to you.

**Q34.** Which email wording and templates do organisers want to edit themselves without code changes (e.g. promotion, cancellation, reminder text)?

**A.** All of them. Every kind of mail gets its own file under `templates/`, so the secretary can reword it without touching code.

**Q35.** Will the screens' builder or other systems want change notifications (e.g. webhooks) rather than polling, and should the API be versioned (e.g. /v1/...) or is keeping to the contract's paths enough?

**A.** That's up to you.

**Q36.** Should old outbox email files be pruned after some time or kept forever, and should operational events (signups, promotions, emails sent, errors) be logged to a file under DATA_DIR or just to stderr?

**A.** Pruning I haven't thought about, your call. The logging is up to you.

**Q37.** Which time zone is "club time" for the 09:00 reminder (e.g. Europe/London), should it follow daylight saving, and should it be a setting in config.json?

**A.** It's the club's own zone, set once in `DATA_DIR/config.json` as `timezone`, an IANA name, with `Europe/London` if it's left out. It follows daylight saving, because everyone is in one place and "9:00" has to mean 9:00 on the clock.

**Q38.** Your reminder answer mentions a "last-24-hours rule". What is it (no drop-outs, no waiting-list promotions, or no sign-ups in the final 24 hours before a trip?), and should I build it now (e.g. a drop-out deadline) or only leave room for it?

**A.** It isn't any of those. In the last 24 hours before a trip, a freed place isn't handed out automatically. Everyone waiting is emailed and the first to accept gets it, because someone moved up an hour before may never see it and the seat goes empty. Build it now. The hours come from `late_window_hours` in the config, and accepting is `POST /trips/{id}/accept` with `{}`, which answers 200 `{"status": "going"}`.

**Q39.** Your answer on what members see mentions an "offered" status. Since a freed place goes automatically to the first person waiting, is there any case where a place is offered but not yet accepted, or can I leave "offered" unused?

**A.** Don't leave it unused. Inside the last 24 hours a freed place is offered to everyone waiting, and they show as "offered" until somebody takes it with `POST /trips/{id}/accept`.

**Q40.** Can organisers remove or demote other organisers or themselves, and should the server refuse to remove or demote the last active organiser so the club is never locked out?

**A.** I haven't thought about that. Your call.

**Q41.** What should happen when a member is removed (switched off): should their existing sessions and pending login links stop working immediately, and should a login-link request for them get the same-looking reply with no email sent?

**A.** They're switched off, so they can't log in at all, and that includes sessions and links they already have. A link request for them gets the same reply as anyone else and sends no mail, because the reply must never show who's in the club.

**Q42.** What happens to a cancelled trip: should it refuse new sign-ups and drop-outs with a 4xx, have its pending reminders cancelled, and keep its going/waiting lists visible to organisers? Can organisers still edit or cancel a trip that has already started?

**A.** It stays in the list marked `cancelled: true`, and everyone signed up or waiting gets an email, because a trip that vanishes makes people phone. Refusing sign-ups and drop-outs, the reminders, the lists, and editing a trip that has started I haven't thought about. Your call.

**Q43.** If a trip's start time (or title) is changed, should going and waiting people be emailed, and how should reminders be rescheduled? If the reminder time has already passed (trip created late, start moved) or the server was down when a reminder was due, should I send it once immediately (as long as the trip hasn't started) or skip it?

**A.** Emailing people about a changed time or title I haven't thought about. Your call. If the server was down when a reminder was due, it still goes out, exactly once. A trip created or moved late I haven't thought about. Your call.

**Q44.** Can an organiser view the full list of members (names, emails, phones) through an endpoint, or is member data only visible per trip? Should members be able to read their own record?

**A.** I haven't thought about that. Your call.

**Q45.** Should members see the full name and phone of organisers (e.g. as trip contacts), or does the first-name-and-initial rule apply to everyone who is not an organiser?

**A.** I haven't thought about that. Your call.

**Q46.** Should outgoing mail to organisers or members ever include other members' phone numbers or full names (e.g. in cancellation or promotion emails), or only the trip title and time?

**A.** I haven't thought about that. Your call.

**Q47.** For failed mail: is it enough to keep it in DATA_DIR/mail_failures and list it at GET /mail/failures (to, subject, body, kind, time, error) with no retry? Should login-link mails be redacted or excluded there, since their bodies contain login links?

**A.** Yes. Keeping the failed mail and listing it at `GET /mail/failures` as `{"failures": [...]}` is what matters, so organisers can see what didn't go. Retrying is your call. Redacting login links I haven't thought about. Your call.

**Q48.** Is a per-client or per-IP limit on failed or repeated login attempts (token guesses) wanted, or is the 128-bit random token enough?

**A.** I haven't thought about that. Your call.

**Q49.** Startup and config: should the login link base URL (https://club.example/login) be configurable, and should the server refuse to start without ORGANISER_EMAIL? If config.json is missing or invalid, use defaults (2 days, 09:00) with a warning or refuse to start? Should edits to templates or config.json take effect without a restart?

**A.** The base URL and ORGANISER_EMAIL I haven't thought about. Your call. A broken `config.json` or an unknown time zone means it refuses to start, printing one plain line and exiting non-zero. It never falls back quietly. Config and templates are read at start, so a change needs a restart.

**Q50.** How many trips and members should I expect at most, and is it fine to store everything in a single SQLite file (standard library) under DATA_DIR with atomic writes?

**A.** About 200 members. How many trips I haven't thought about. The storage is up to you.

**Q51.** Should the server write a log file under DATA_DIR, or is stderr enough (I'd default to stderr plus an events log file)?

**A.** That's up to you.
