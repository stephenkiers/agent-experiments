# Questions put to the client, and the client's answers

**Q1.** When a member drops out of a full trip and people are waiting, should the first person on the waiting list automatically get the place (and an email), even if the trip's places were changed at the same moment, or should an organiser confirm it? In future, should a promoted person have a limited time to confirm, or is automatic promotion permanent?

**A.** Yes. The first person waiting gets the place automatically and is emailed, with no organiser in the loop. It's fair and it's no work for anyone. The promotion stands and they don't have to confirm. I haven't thought about the places changing at the same moment, so that's your call.

**Q2.** If an organiser raises a trip's places, should waiting people be promoted automatically in order and emailed?

**A.** Yes. They move up by the normal rules, in order, and each one is emailed.

**Q3.** If an organiser lowers a trip's places below the number going, should the change be refused, should existing going members keep their places and only new signups stop, or should the most recent sign-ups move to the front of the waiting list and be notified?

**A.** Don't refuse it and don't move anyone off. Everyone going keeps their place, the trip is just over-full and takes no more sign-ups, and the organiser sorts it out. The tool doesn't throw anyone off a trip by itself.

**Q4.** If two signups for the last place arrive at the same time, is it right to serialise them so exactly one gets the place and the other goes on the waiting list?

**A.** Yes. Exactly one gets the place and the other goes on the waiting list, in the order they arrived. A double-booked seat strands someone.

**Q5.** If a member signs up twice for the same trip, or drops out when not signed up, should that be refused with a 4xx or treated as harmless success returning their current status?

**A.** Treat it as harmless. Return 200 with their current state, the same place or position as before, and take no second place. They click twice, and an error makes them phone.

**Q6.** Should signing up for or dropping out of a trip that has already started or been cancelled be refused, and is there any cut-off (e.g. no dropouts within X hours of the start)?

**A.** Once a trip has started, signing up is refused. Dropping out is refused too, with a plain message that the trip has started, and they still show as going. There's no cut-off before the start, though: they can drop out right up to it. I haven't thought about a cancelled trip. Your call.

**Q7.** How long before a trip should the reminder be sent (e.g. 24 hours), and should it go only to going members and not those on the waiting list? Should the timing and email wording be adjustable by organisers without a code change?

**A.** Two days before, at 09:00 club time, and only to people who have a place, not those waiting. It should tell them how to drop out. Two days gives us time to fill a freed place. The timing goes in `config.json` as `reminder_days` and `reminder_hour`, and the wording goes in a file under `templates/`, so neither needs a code change.

**Q8.** If someone signs up late (inside the reminder window), or a waiting person is promoted after the reminder time has passed, should they still get a reminder or only the sign-up/change email? If the clock jumps past the reminder time or the server was down then, should a reminder still be sent for trips not yet started, and what about trips already started?

**A.** Anyone who gets a place after the reminder time has passed is sent the reminder at once, one time. If the clock jumps or the server was down, each reminder still goes out exactly once. I haven't thought about trips that have already started. Your call.

**Q9.** If the server restarts or crashes mid-run, must everything survive exactly (trips, signups, waiting lists, sessions, unused login tokens, reminders already sent), and must a reminder never be sent twice?

**A.** A sign-up that was confirmed must survive the server being killed, and a reminder must never go out twice. I haven't thought about sessions and unused login links. Your call.

**Q10.** When a trip is cancelled, who should be emailed (going and waiting members), and should pending reminders be dropped?

**A.** Everyone signed up or waiting gets an email. The trip stays in the list with `cancelled: true` so it doesn't just vanish. I haven't thought about pending reminders. Your call.

**Q11.** If an organiser changes a trip's starts_at, should going and waiting members be emailed and the reminder be rescheduled to the new time?

**A.** I haven't thought about that. Your call.

**Q12.** Should GET /trips show past and cancelled trips to members (marked with a status such as cancelled), or only upcoming active trips?

**A.** Trips are listed soonest first, and past ones are left out unless asked for. Cancelled trips stay in the list, marked `cancelled: true`, because a trip that vanishes makes people phone.

**Q13.** How long should a login link stay valid, and should it be single-use (e.g. 15 minutes, single-use)?

**A.** Seven days, and it can be used more than once. Members open mail days late and click twice, and nothing here is worth stealing.

**Q14.** How long should a session last before the member must log in again (e.g. 30 days, or until the member is deleted), and should the lifetimes be configurable?

**A.** Ninety days. I haven't thought about making that configurable. Your call.

**Q15.** Should a login request for an unknown or deleted email address silently return the same 200 reply as for a member, with no email sent, so nobody can discover who belongs?

**A.** Yes. Give exactly the same reply whether or not the address belongs to a member. Don't create anyone and don't send any mail. Otherwise anyone could find out who's in the club.

**Q16.** Should login requests be rate-limited per email address and per client to prevent flooding a member's inbox (e.g. a few per hour)?

**A.** Yes. At most three links per email address per hour, counting addresses that aren't members too. The reply stays the same either way. I haven't thought about limiting per client. Your call.

**Q17.** When an organiser deletes a member, should they be removed from all trips and waiting lists (promoting and emailing waiting people), should their sessions and login links stop working immediately, and should they get an email?

**A.** Don't delete them; switch them off so they can't log in. Their places on future trips are freed and passed on by the normal rules. Past trips still show them, because the club wants its history. They don't get an email.

**Q18.** Can organisers create other organisers (POST /members with organiser true) or demote and delete them, including themselves? Should the last organiser be protected? Can an organiser also sign up for trips as a member? Is 'organiser' vs 'member' enough for two years, or will finer roles be needed (organiser of certain trips, super-admin)?

**A.** Only organisers can add members. Organiser versus member is enough: any organiser can do anything on any trip. Each trip has a list of `contacts` chosen from the organisers. I haven't thought about protecting the last organiser, demoting, or organisers signing up as members. Your call.

**Q19.** Can a member only sign up or drop out themselves, and should organisers be able to add or remove a member from a trip on their behalf?

**A.** Members act only for themselves. An organiser can sign a member up or drop them out on their behalf by passing `member_id`, and the member is emailed, because some members phone.

**Q20.** Can members see other members' names, emails or phone numbers, or only organisers (members see only counts)? Should a member see their own status (going/waiting/position) on GET /trips and GET /trips/{id}?

**A.** Phone numbers and full names are for organisers only. A member with a place sees the others going as first name and initial, like "Mary O.". A member without a place sees only how many are going. Yes, they see their own state in `me` as going, waiting with their `position`, offered or none, but not how long the waiting list is.

**Q21.** Should members be allowed on multiple trips that overlap in time, or should that be warned about or blocked?

**A.** I haven't thought about that. Your call.

**Q22.** What limits apply: should the waiting list be capped, is there a minimum for places (may a trip have zero places), and must starts_at be in the future when creating a trip?

**A.** I haven't thought about that. Your call.

**Q23.** When a waiting member drops out, should those behind them move up with an email giving their new position, and should members who drop out get a confirmation email?

**A.** The people behind them move up, so positions stay counted from 1 with no gaps. I haven't thought about emailing them their new position, or about sending a drop-out confirmation. Your call.

**Q24.** Should creating a member send a welcome email, and should a duplicate email address be refused?

**A.** I haven't thought about a welcome email, so that's your call. A duplicate address is refused: every member has their own. Compare addresses ignoring case and spaces.

**Q25.** What size should I plan for (about 200 members, how many trips, how many simultaneous signups, possible growth to 1,000+), and is a single-process server with a lock acceptable, or might it later run on multiple processes or machines?

**A.** About 200 members and six or so organisers, run by volunteers. The rest is up to you.

**Q26.** If the data folder has a corrupt or partly written file after a crash, should the server refuse to start or skip the bad item and log it?

**A.** I haven't thought about that. Your call.

**Q27.** Should the server log events (signups, emails sent, errors) to a file or stdout, and is there anything that must not be logged, such as login tokens or phone numbers?

**A.** That's up to you.

**Q28.** If ORGANISER_EMAIL is changed between restarts, should the new address also become an organiser, with the old one kept?

**A.** I haven't thought about that. Your call.

**Q29.** How long should past trips, signups and history be kept (e.g. two years or more for attendance reports), and should old outbox files, expired tokens and sessions be cleaned up or kept forever? Should a full audit history of changes (who signed up, dropped, was promoted, when, by whom) be recorded?

**A.** Anything an organiser does for someone else, or to a trip, is recorded with who did it and when. Organisers can read it at `GET /log`. When a member says "I never dropped out", someone has to be able to check. I haven't thought about how long to keep things. Your call.

**Q30.** When a member is deleted, should their personal data (phone, email) and past signups be erased entirely, anonymised or kept, given retention or privacy rules such as GDPR?

**A.** Keep them. A removed member is switched off, not deleted, and past trips still show them, because the club wants its trip history. I haven't thought about GDPR beyond that. Your call.

**Q31.** Is it acceptable that outbox emails contain login tokens in plain files readable by anyone with access to DATA_DIR (needed for the tests), with tokens and sessions otherwise stored hashed on disk?

**A.** I haven't thought about that. Your call.

**Q32.** Is a simple file/JSON store acceptable for the next two years, or should it use a versioned, migratable format? Who will operate the server (backups, upgrades, restores), do you want a simple backup/restore of the data folder, and will you need CSV import of members or export of attendance and member lists?

**A.** The storage format is up to you. What matters is that an organiser can take everything out as one JSON file with `GET /export`, and a new server can start from it with `IMPORT_FILE`, because the club must be able to leave. I haven't thought about CSV or who runs the server. Your call.

**Q33.** Do you expect other notification channels in future (SMS, push, calendar invites), per-member opt-out of emails such as reminders, or a separate mailer reading the outbox (with a status marker or retry record on each outbox file)?

**A.** How mail is sent must be swappable by a setting: `MAIL_SENDER` names a Python module with `send(message)`, and the default writes to the outbox. The club will move to a mail service later. I haven't thought about other channels or opting out. Your call.

**Q34.** Should members be able to hold more than one email address or change their email while keeping their history?

**A.** Every member has their own single address. I haven't thought about changing it. Your call.

**Q35.** Might the club later want extra fields on trips (location, difficulty, cost, description, meeting point, signup deadline) or members (emergency contact, dietary needs), and is it fine to store and return unknown extra fields? Might it also want recurring trips, series or seasons, or payments and refunds tracked against signups?

**A.** I haven't thought about that. Your call.

**Q36.** Should I put a version prefix on paths such as /v1, or promise to keep the current paths stable, so the front-end builder's screens don't break?

**A.** That's up to you.

**Q37.** What time zone is 'club time' for the 09:00 reminder (for example Europe/London, which follows daylight saving), is it one fixed zone for the whole club, and should the reminder email show the trip's start time in that zone?

**A.** One zone for the whole club, set once in `config.json` as `timezone` (an IANA name, `Europe/London` if it isn't set, so yes, it follows daylight saving). Everything sent and shown uses that zone, including the start time in the reminder, written as 24-hour `HH:MM`. Everyone is in one place, so "9:00" must mean 9:00.

**Q38.** When an organiser signs a member up for a full trip, should the member go on the waiting list like anyone else, or can the organiser force them onto a place even if that makes the trip over-full?

**A.** They go on the waiting list like anyone else. An organiser signs them up by passing `member_id`, but it's the same sign-up. I haven't thought about letting an organiser force someone onto a full trip. Your call.

**Q39.** Since promotion from the waiting list is automatic with no confirmation, should I leave 'offered' out entirely, so a member's state in `me` is only going, waiting (with position) or none?

**A.** No, keep `offered`. In the last 24 hours before a trip a freed place isn't given automatically. Everyone waiting is emailed and the first to accept gets it, with `POST /trips/{id}/accept`. Someone moved up an hour before may never see it, and the seat goes empty.

**Q40.** What are the trip `contacts` (chosen from the organisers) for? Should members see their names and phone numbers or emails on the trip and in emails, which fields should they see, and should contacts get an email when someone signs up or drops out?

**A.** They're the organisers looking after that trip. Replies to the trip's emails go to all of them in `reply_to`, because members reply to emails and a person must get it. The trip's `contacts` is a list of organiser member ids, set with `PATCH /trips/{id}`, starting as the organiser who made it, and if none are left replies go to the club contact in the config. I haven't thought about which of their details members see, or about emailing contacts on each sign-up or drop-out. Your call.

**Q41.** If the mail service is down or a send fails, should the sign-up or change still go through with the email retried afterwards, or should the action fail?

**A.** The sign-up still goes through. A sign-up must not be lost because the mail service is down. The failed mail is kept and organisers can list it at `GET /mail/failures`. I haven't thought about retrying it automatically. Your call.

**Q42.** What should the reminder email say about how to drop out, given the back end has no screens yet: a link to the club site, 'reply to this email', or the contact's name and details?

**A.** I haven't thought about that. Your call.

**Q43.** If an organiser changes a trip's start time, should I email everyone going or waiting and move the reminder to the new time (sending it at once if that time has already passed)?

**A.** I haven't thought about that. Your call.

**Q44.** Should an organiser be able to un-cancel a trip, or is cancelling final (with the people on it not restored)? I plan to make it final.

**A.** I haven't thought about that. Your call.

**Q45.** If `IMPORT_FILE` is set but `DATA_DIR` already holds data, should the server ignore the import and keep the existing data, or refuse to start?

**A.** I haven't thought about that. Your call.
