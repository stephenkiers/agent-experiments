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

**Q52.** If the club grows well past 200 members, or other clubs want to use this same service, how many members and trips must it handle, and would separate clubs need their own data, organisers and settings inside one running instance?

**A.** About 200 members is what we are. Bigger numbers, or other clubs sharing one instance, I haven't thought about. Your call.

**Q53.** If the person who runs the server changes (say the volunteer organiser hands over to someone non-technical), what must be possible without a developer: moving or backing up the data, restoring it after a failure, changing config or email wording, and seeing what went wrong?

**A.** The main thing is that the club can take everything out as one JSON file with `GET /export`, and a new server can start from that file with `IMPORT_FILE`, so whoever takes over can move it or bring it back. Ask me about specifics.

**Q54.** When the screens' builder (or another system such as a club website or calendar) connects, what must they be able to do beyond the current contract, for example get change notifications, list members, export attendance, or use a stable versioned API that won't break when you change things?

**A.** Change notifications and versioning are up to you. Listing members I haven't thought about, so that's your call. For attendance, an organiser can already take everything out as one JSON file with `GET /export`.

**Q55.** When the club moves to a real mail service, must mail be sent reliably with retries, be rate-limited, support bounces and unsubscribes, or must members be able to choose how they are notified (email, SMS, none)?

**A.** It should be swappable by a setting: `MAIL_SENDER` names a Python module with `send(message)`, and the default writes to the outbox. Retries, rate limits, bounces, unsubscribes and SMS I haven't thought about. Your call.

**Q56.** In the next two years do you expect trips to need new rules or fields (price and payment, drop-out deadlines, guests, trip leaders, location, difficulty, per-member limits, recurring trips), and should organisers be able to add such fields or rules themselves without a developer?

**A.** The club's numbers live in `DATA_DIR/config.json`, not in code, because they'll be argued about at the next committee meeting. New fields or rules beyond that I haven't thought about. Your call.

**Q57.** If members ask to see, correct or delete their personal data (name, phone, email), or the club has to follow privacy law, what must be possible, and how long must trip history and attendance records be kept before they are erased or anonymised?

**A.** A removed member is switched off, not deleted, because the club wants its trip history. Members seeing or correcting their own data, privacy law, and how long history is kept I haven't thought about. Your call.

**Q58.** If the club stops using this service or moves to another system, what must be exportable (members, trips, attendance history) and in what format, and should a switched-off member be able to be reactivated later?

**A.** Everything comes out as one JSON file from `GET /export`, including the organiser log and failed mail, and a new server can start from it with `IMPORT_FILE`. The club has to be able to leave. Reactivating a switched-off member I haven't thought about. Your call.

**Q59.** If members change email address or use a different login method later (for example passwords, single sign-on, or a shared device), what must be possible, and should a member be able to update their own email, name and phone and log out of all their sessions?

**A.** How a member is identified has to be swappable by a setting, because the national association plans one login for all clubs: `AUTH=header` trusts the `X-Member-Email` header and sends no links. Members changing their own email, name or phone, and logging out everywhere, I haven't thought about. Your call.

# The plan a developer sent the client, and what the client said

**1.** If a member who is already going drops out of a trip that is over-full (more going than places), nobody is promoted until the number going falls below the places.

**Client:** Fine.

**2.** If an organiser lowers places below the number going, the change is accepted, no email is sent about it, and the trip shows as over-full to the organiser until enough people drop out.

**Client:** Fine.

**3.** If an organiser raises places while the trip is inside the last 24 hours, the new places are offered to everyone waiting instead of being handed out in order.

**Client:** Fine.

**4.** A trip is 'in the last 24 hours' from the moment it is less than `late_window_hours` before the start, read from the clock at the time of each action.

**Client:** The late rule starts at exactly `late_window_hours` before the start, not just after it. At 24 hours on the dot, it already applies.

**5.** If a place frees up inside the last 24 hours, every waiting person is emailed an offer and shows as 'offered' (keeping their position). The first to accept gets the place, and the others go back to 'waiting'.

**Client:** As soon as someone takes the place, everyone else who got the offer is emailed that it has gone. Otherwise people are left thinking it might still be theirs.

**6.** If two places are free in the last 24 hours, the first two to accept get them, and everyone else stays offered until the places are gone.

**Client:** Fine.

**7.** If someone tries to accept when no place is left, they are refused with a 409 and a plain message that the place has gone, and they stay on the waiting list.

**Client:** Fine.

**8.** If someone tries to accept when they were never offered a place (not waiting, or no free place), they are refused with a 409. If they are already going, accept just returns 200 going.

**Client:** Fine.

**9.** If someone signs up for a full-looking trip while a freed place is still on offer, they join the end of the waiting list, get the same offer email, and may accept like the others.

**Client:** Fine.

**10.** When the trip starts, any unaccepted offers simply lapse and nobody is emailed about it.

**Client:** The offer staying open until the start is right, but the organisers must hear about it. If a place is still empty a set number of hours before the start, the trip's organisers are emailed. That's the `empty_place_alert_hours` setting, 6 unless changed. An empty seat is the worst outcome.

**11.** If someone on the waiting list drops out, the others move up a position silently, with no email.

**Client:** Fine.

**12.** A member is emailed when they get a place, when they are put on the waiting list, when they drop out, when they are promoted from the waiting list, when they are offered a place, and when a trip changes or is cancelled. Each of these has its own template file under `templates/`.

**Client:** Fine.

**13.** A promoted member gets a different email from a plain sign-up confirmation, saying that a place has opened up for them.

**Client:** Fine.

**14.** Organisers are not emailed when members sign up, drop out or are promoted. They see it by reading the trip.

**Client:** Fine.

**15.** Emails only contain the trip title and start time (shown in club time) and, for the reminder, how to drop out. They never name other members or give phone numbers.

**Client:** Fine.

**16.** If an organiser changes a trip's title or start time, everyone going and everyone waiting is emailed the new details. A change to places alone only emails the people who are promoted or offered because of it.

**Client:** Fine.

**17.** If an organiser changes the start time, the reminder moves to the new time. If the reminder had already been sent to someone, they do not get a second one.

**Client:** Fine.

**18.** A person gets at most one reminder per trip, even if they drop out and sign up again, or the trip is moved.

**Client:** Fine.

**19.** If the reminder time has already passed when a trip is created or moved, everyone who has a place gets the reminder straight away, once, as long as the trip has not started.

**Client:** Fine.

**20.** A trip that is cancelled or has started never sends reminders, and any reminder not yet sent is dropped.

**Client:** Fine.

**21.** A member who dropped out, or was never given a place, gets no reminder. Waiting people get none unless they have been given a place.

**Client:** Fine.

**22.** If an organiser cancels a trip, it stays in the list with `cancelled: true`, organisers can still see who was going and waiting, and everyone going or waiting is emailed once.

**Client:** Fine.

**23.** If someone tries to sign up, drop out or accept on a cancelled trip, they are refused with a 409 and a message that the trip is cancelled.

**Client:** Fine.

**24.** If an organiser cancels a trip that is already cancelled, it returns 200 and no second set of emails goes out.

**Client:** Fine.

**25.** If an organiser tries to edit or cancel a trip that has already started or is already cancelled (for edits), it is refused with a 409 and a message saying so.

**Client:** Fine.

**26.** The trip list leaves out trips that have already started unless the caller adds `?past=1`. It is sorted soonest start first, and cancelled upcoming trips are included.

**Client:** Fine.

**27.** `places_taken` counts only people going, never those waiting or offered.

**Client:** Guests count too. A member who brings a guest takes two places, so that booking counts 2 in `places_taken`.

**28.** A trip needs a title that is not blank (up to 200 characters, spaces trimmed), a `starts_at` in ISO 8601 UTC with the `Z`, and `places` as a whole number of at least 1. Anything else is refused with a 400 and a message naming the field.

**Client:** Name what's wrong in plain words a member could read, like "the start time", not the field's code name. The screens show the message as it is.

**29.** A new trip, or a changed start time, must be in the future. Otherwise it is refused with a 400.

**Client:** Fine.

**30.** A PATCH that changes nothing, or has no recognised fields, is refused with a 400.

**Client:** Fine.

**31.** Members can be on overlapping trips, and there is no limit on how many trips one member signs up for.

**Client:** Fine.

**32.** An organiser can sign themselves up for trips like any member.

**Client:** Fine.

**33.** If an organiser signs up or drops out someone through `member_id`, and that member does not exist or has been removed, it is refused (404 for unknown, 409 for removed).

**Client:** Fine.

**34.** An organiser can create other organisers with `organiser: true`.

**Client:** Fine.

**35.** Nobody can remove the last active organiser, including themselves. It is refused with a 409 saying the club needs at least one organiser. Any other organiser can be removed.

**Client:** Fine.

**36.** If an organiser creates a member whose email matches a removed member's, it is refused as a duplicate, with a message that the person was removed. There is no way to bring a removed member back for now.

**Client:** Fine.

**37.** A new member gets no email when an organiser adds them. They ask for a login link when they want to come in.

**Client:** Fine.

**38.** An email address for a member must look like an address (one @ with text either side), and name must not be blank. Otherwise it is refused with a 400.

**Client:** Fine.

**39.** If a login link is requested without a usable email in the request, it is refused with a 400. That reveals nothing about who is in the club.

**Client:** Fine.

**40.** If the same link is requested a fourth time within an hour for one address, the reply is the same 200 and no mail is sent. The hour counts from the earliest of the last three.

**Client:** Fine.

**41.** If a login link is expired (older than 7 days), unknown, or belongs to a removed member, `POST /login` is refused with a 401 and the same plain message in each case.

**Client:** Fine.

**42.** If there is no session, an expired session, or a session of a removed member, any call is refused with a 401. A member calling an organiser-only call gets a 403.

**Client:** Fine.

**43.** Unknown trips or members give a 404, a call that clashes with the current state gives a 409, and bad input gives a 400. Every refusal has a JSON body with a plain `error` message.

**Client:** Call that field `message`, not `error`, and make it a full plain sentence a member could read. The screens will show it as it is.

**44.** There is no limit on how often someone can guess a login link, because the links are long random numbers that cannot be guessed.

**Client:** Fine.

**45.** A member who has a place sees the names of others going as first name and initial, and organisers appear the same way to members. Members without a place see only the number going.

**Client:** Fine.

**46.** If a member is waiting or offered, they see their own `position`. If they have no place and are not on the list, `me` says `none`.

**Client:** Fine.

**47.** Organisers see people who are offered in the `waiting` list, in their order, and see everyone else's full names and phones.

**Client:** Fine.

**48.** Members cannot list other members or read their own record. There is no member list for organisers beyond the trip lists and `GET /export`.

**Client:** Fine.

**49.** Members cannot change their own email, name or phone, and cannot log out of all sessions. An organiser would have to remove and re-add them.

**Client:** Fine.

**50.** Login and session tokens are stored hashed on disk, and all data files are readable by the server's owner only.

**Client:** Fine.

**51.** If a mail cannot be sent, the action still goes ahead, the failure is kept and listed for organisers only, and the server does not retry. The login link in a failed login mail is blanked out in that list.

**Client:** Fine.

**52.** Mail from `MAIL_SENDER` that raises an error is treated the same as a failed write.

**Client:** Fine.

**53.** The link in a login email starts with `https://club.example/login` unless `login_base_url` in `config.json` says otherwise.

**Client:** Fine.

**54.** If `ORGANISER_EMAIL` is missing or blank, the server refuses to start with one plain line and a non-zero exit. The first organiser's name is the email address until changed.

**Client:** Fine.

**55.** If a template file is missing or has an unknown placeholder, the server refuses to start with one plain line. The first line of each template is the subject, and the rest is the body.

**Client:** Fine.

**56.** If `config.json` has a wrong type or value (for example a non-whole number of days, an hour outside 0 to 23, or negative late-window hours), the server refuses to start with one plain line. Missing keys use `reminder_days` 2, `reminder_hour` 9, `late_window_hours` 24 and `timezone` Europe/London.

**Client:** Fine.

**57.** `GET /export` is for organisers only and contains members, trips, signups, waiting order, the organiser log and failed mail, but not sessions or login links. Everyone has to log in again after a move.

**Client:** Fine.

**58.** `IMPORT_FILE` is only used when `DATA_DIR` has no data yet. If data is already there, the server refuses to start with one plain line rather than overwrite anything.

**Client:** Fine.

**59.** With `AUTH=header`, a call with no `X-Member-Email` header, or one for an unknown or removed member, is refused with a 401, and the login calls are not available.

**Client:** Fine.

**60.** Everything is kept by one server process on one machine, and a second server on the same `DATA_DIR` is not supported.

**Client:** Fine.

# The names a developer sent the client, and what the client said

**1.** Setting `AUTH` is an environment variable. Its values are `token` (login links, the default) and `header`; any other value makes the server refuse to start.

**Client:** Fine.

**2.** Setting `MAIL_SENDER` is an environment variable. It holds the importable Python module name, and it is unset by default, which means the built-in outbox writer is used.

**Client:** Fine.

**3.** The module named by `MAIL_SENDER` is called as `send(message)`, where `message` is a dict with exactly the keys `to`, `subject`, `body` and `kind`. Any exception it raises counts as a failed mail.

**Client:** The `message` passed to `send(message)` should be the same dict that would have been written to the outbox. That includes `reply_to`, the list of the trip's contacts' addresses, because replies have to reach a person.

**4.** Setting `login_link_days` lives in `DATA_DIR/config.json`. It is a whole number of at least 1, and the default is 7.

**Client:** Fine.

**5.** Setting `session_days` lives in `DATA_DIR/config.json`. It is a whole number of at least 1, and the default is 90.

**Client:** Fine.

**6.** Setting `login_links_per_hour` lives in `DATA_DIR/config.json`. It is a whole number of at least 1, and the default is 3.

**Client:** Fine.

**7.** Setting `empty_place_alert_hours` lives in `DATA_DIR/config.json`. It is a whole number of at least 0, and its default is the 6 the client gave. The client's `reminder_days`, `reminder_hour`, `late_window_hours`, `timezone` and `login_base_url` keep the client's defaults.

**Client:** Fine.

**8.** A key in `config.json` that I do not define makes the server refuse to start with one plain line. A missing `config.json` file means all defaults.

**Client:** Fine.

**9.** Startup failures print one line to stderr in the form `club: <reason>` and exit with status 1.

**Client:** Fine.

**10.** Mail `kind` values other than `login` and `reminder` are: `going`, `waiting`, `dropout`, `promoted`, `offer`, `offer_taken`, `trip_changed`, `trip_cancelled` and `empty_place_alert`.

**Client:** Fine.

**11.** Template files are `templates/<kind>.txt`, one for each of the 11 kinds, including `login` and `reminder`. The first line is the subject and the rest is the body. A missing file stops startup.

**Client:** Fine.

**12.** Template placeholders use the form `{name}`. The allowed names are `{title}` and `{starts_at}` (club time, for example `Saturday 1 May 2027, 09:00`) in every template, plus `{link}` in `login` only. Any other placeholder stops startup.

**Client:** Fine.

**13.** Outbox files are named `DATA_DIR/outbox/<UTC timestamp>-<sequence number>.json`. They contain only `to`, `subject`, `body` and `kind`.

**Client:** Each outbox file must also carry `reply_to`, a list of addresses, so replies go to the trip's contacts by name and never to a no-reply.

**14.** The `offer_taken` mail goes to every other person who got the offer, as soon as the place is taken. The `empty_place_alert` mail goes once per trip to every active organiser, if a place is still empty `empty_place_alert_hours` before the start.

**Client:** The `empty_place_alert` should go to the trip's contacts, not to every organiser. That's the trip's `contacts` list, falling back to the `club_contact` in the config if none is left.

**15.** The reminder body tells the member to log in and use the drop-out option on the trip. It contains no phone numbers and no other member's name.

**Client:** Fine.

**16.** Data is stored in one SQLite file at `DATA_DIR/club.db`, and events are logged to `DATA_DIR/events.log` and to stderr. Both are readable by the owner only (mode 0600).

**Client:** Fine.

**17.** `id` and `member_id` are whole numbers, assigned in order starting at 1.

**Client:** Fine.

**18.** `POST /signup` accepts an optional body field `guests`, which is 0 or 1 and defaults to 0. A booking with a guest takes 2 places and counts 2 in `places_taken`. Any other value gets a 400.

**Client:** The guest is named, so the field is `guest_name`, not a count. A booking with a `guest_name` takes two places and counts 2 in `places_taken`.

**19.** `POST /signup` answers `{"status": "offered", "position": n}` when the trip is inside the late window and a place is on offer, and the person is added to the waiting list.

**Client:** Fine.

**20.** `POST /trips/{id}/dropout` answers 200 `{"status": "none"}`, including when the person was not signed up.

**Client:** Fine.

**21.** `POST /trips/{id}/cancel` and `PATCH /trips/{id}` answer 200 with the trip as an organiser sees it. `DELETE /members/{id}` answers 200 `{}`.

**Client:** Fine.

**22.** `POST /login/request` always answers 200 `{"message": "If that address belongs to a member, a login link has been sent."}`.

**Client:** Fine.

**23.** `POST /members` takes `phone` as an optional string defaulting to an empty string, and `organiser` as an optional boolean defaulting to false.

**Client:** Fine.

**24.** Every trip also has `cancelled`, a boolean that is always present, `true` or `false`.

**Client:** Fine.

**25.** A trip read by a member has `me`, an object `{"status": "going"|"waiting"|"offered"|"none"}` that also has `position` (a whole number from 1) when the status is waiting or offered. Organisers get `me` too.

**Client:** Fine.

**26.** A trip read by a member who has a place also has `going`, a list of plain strings like `"Mary O."`. A member without a place gets no `going` key and reads the count from `places_taken`. Members never get `waiting`.

**Client:** Make each entry in `going` an object, `{"name": "Mary O."}`, not a plain string.

**27.** `going` and `waiting` appear only on `GET /trips/{id}`, never in the list. Each entry in `going` also has `guests` (0 or 1). Each entry in `waiting` also has `status`, which is `waiting` or `offered`.

**Client:** Guests have names, so each entry in an organiser's `going` and `waiting` lists should carry `guest_name`, not a `guests` count.

**28.** A trip read by an organiser also has `over_full`, a boolean that is true when `places_taken` is greater than `places`.

**Client:** Fine.

**29.** `GET /trips` answers `{"trips": [...]}`. Each trip in it has the same fields a single trip read has, except `going` and `waiting`. There is no paging.

**Client:** Fine.

**30.** `GET /export` is organiser-only and answers 200 with one JSON object with the keys `format` (the number 1), `members`, `trips`, `signups`, `organiser_log` and `mail_failures`.

**Client:** Fine.

**31.** In the export, each `signups` entry is `{"trip_id", "member_id", "status", "guests", "position", "reminded"}`. `status` is `going` or `waiting`, and `position` is set only for waiting entries.

**Client:** The guest's name has to come out with the booking, so each entry should carry `guest_name` instead of a `guests` count. Otherwise the export isn't whole.

**32.** Each `organiser_log` entry is `{"at", "by", "action", "detail"}`. `at` is ISO 8601 UTC, `by` is a member id, and `action` is a short word such as `trip_created`, `trip_changed`, `trip_cancelled`, `member_added`, `member_removed` or `signup_for_member`.

**Client:** Organisers read the log at `GET /log`, answering `{"log": [...]}`. Each entry should be `{"at", "by", "action", "member", "trip_id"}`, with `by` and `member` as email addresses rather than ids, so someone can check who did what to whom.

**33.** Each `members` entry in the export is `{"id", "email", "name", "phone", "organiser", "active"}`.

**Client:** Fine.

**34.** A 400 refusal for bad trip or member input uses `message` text in plain words naming the thing wrong, for example `Please give the trip a title.` or `The start time must be in the future.`

**Client:** Fine.

**35.** `POST /login` refuses an expired, unknown or removed-member link with 401 and the `message` `That login link is not valid any more. Please ask for a new one.`

**Client:** Fine.

**36.** A call with no valid session is refused with 401 and the `message` `Please log in first.` An organiser-only call by a member is refused with 403 and the `message` `Only organisers can do that.`

**Client:** Fine.

**37.** Refusals for a cancelled trip say `This trip has been cancelled.` A refused sign-up or drop-out on a started trip says `This trip has already started.`

**Client:** Fine.

**38.** `POST /trips/{id}/accept` when no place is left answers 409 with the `message` `Sorry, that place has already gone.`

**Client:** Fine.

**39.** The 409 refused when removing the last active organiser has the `message` `The club needs at least one organiser.`

**Client:** Fine.

**40.** `GET /mail/failures` is organiser-only. In each failure, the `body` of a `login` mail has the login link replaced by `[removed]`.

**Client:** Fine.
