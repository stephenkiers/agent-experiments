# Questions put to the client, and the client's answers

**Q1.** When a place frees up (a member drops out of a full trip), should the first waiting person be promoted automatically and emailed, or should an organiser decide or approve it? Should promotion be strictly first-come-first-served, or might you later want rules such as priority for some members or limits on trips per member?

**A.** Automatically. The first person waiting gets the place and an email, which is fair and means no work for the organiser. It's strictly first come, first served, and I don't want priority rules.

**Q2.** If a member is offered a place from the waiting list, should they have to confirm it, or are they simply moved to 'going' straight away?

**A.** They're moved to going straight away and emailed. The exception is the last 24 hours before a trip. Then everyone waiting is emailed, and the first to accept with `POST /trips/{id}/accept` gets the place, because someone moved up an hour before might never see it.

**Q3.** When an organiser increases a trip's places, should waiting people be promoted automatically in order, with emails?

**A.** Yes. They move up by the normal rules, in order, and each one gets an email.

**Q4.** When an organiser lowers a trip's places below the number already going, what should happen: refuse the change, let everyone keep their places and just stop new signups, or bump the most recent sign-ups to the waiting list (and tell them)?

**A.** Nobody is removed. The trip is over-full and takes no more sign-ups, and the organiser sorts it out. The tool doesn't throw anyone off a trip by itself.

**Q5.** When an organiser removes a member (DELETE /members/{id}), should their signups on future trips be cancelled with waiting people promoted, should their sessions be invalidated, and should they get an email? Should their personal data be fully erased, or should past trip records keep them in history?

**A.** Switch them off; don't delete them. They can't log in, and their places on future trips are freed and passed on to whoever's waiting. Past trips still show them, because the club wants its history. They don't get an email.

**Q6.** How long before a trip starts should the reminder go out (e.g. 24 hours, 48 hours, or both), and should it be configurable or extendable later?

**A.** One reminder, two days before, at 09:00 club time. That leaves time to fill a freed place before the 24-hour rule starts. Keep it in the config as `reminder_days` and `reminder_hour`, because the committee will argue about the numbers.

**Q7.** Should reminders go only to members who are going, or also to those on the waiting list?

**A.** Only to people with a place. It should also say how to drop out.

**Q8.** If a trip is created, rescheduled, signed up for, or a late promotion happens inside the reminder window (or the clock jumps past it), should a reminder still be sent immediately, or none? Should the promoted person still be emailed?

**A.** If someone gets a place after the reminder time has passed, send them the reminder at once, one time. If the clock jumps or the server restarts, each reminder still goes out exactly once. Yes, the promoted person is emailed as usual. I haven't thought about trips created or rescheduled inside the window. Your call.

**Q9.** When an organiser changes a trip's start time or title, should going and waiting members be emailed, and should the reminder be rescheduled to the new time (even if one was already sent)?

**A.** I haven't thought about that. Your call.

**Q10.** When an organiser cancels a trip, should everyone going and waiting be emailed, and should the trip stay in GET /trips marked as cancelled or disappear?

**A.** Everyone going or waiting gets an email. The trip stays in the list marked `"cancelled": true`, because a trip that vanishes makes people phone.

**Q11.** Should members be blocked from signing up (or dropping out) for a trip that has already started or been cancelled, is there any signup deadline before the start, and what message should they see?

**A.** Once a trip has started, nobody can sign up. Dropping out is refused too, with a plain message saying the trip has started, and they stay listed as going. Every refusal carries a `message` in a full plain sentence. I haven't thought about cancelled trips or a deadline before the start. Your call.

**Q12.** If a member signs up when already going or waiting, or drops out when not signed up, should it be an error (4xx) or an idempotent 200 returning their current status?

**A.** A 200 with their current state, the same as the first time. They click twice, and an error makes them phone.

**Q13.** How long should a login link stay valid, and should it be single-use (e.g. 15 minutes, single-use)? What should the member see if it has expired or been used?

**A.** Seven days, and it can be used more than once. Members open mail days late and click twice, and nothing here is worth stealing. What they see when it's expired should be a plain sentence; the exact wording is your call.

**Q14.** How long should a session last before the member must log in again, and should the login-link and session durations be configurable?

**A.** Ninety days. I haven't thought about making those durations configurable. Your call.

**Q15.** If someone who isn't a member requests a login link, should we reply with the same 200 as for a member and send no email (so membership isn't revealed), or tell them they aren't a member?

**A.** The same reply either way, and no email to a stranger. Otherwise anyone can find out who's in the club.

**Q16.** Should login requests be rate-limited per email and/or per IP to prevent mail flooding or token guessing, and if so at what level (e.g. about 5 per hour per address)?

**A.** At most three links per email address per hour, and requests for addresses that aren't members count too. That stops someone filling a member's inbox. I haven't thought about limiting by IP. Your call.

**Q17.** Should a member be able to see their own status on each trip (going, waiting with position, or not signed up) in GET /trips and GET /trips/{id}, and should there be a 'my signups' listing?

**A.** Yes. A member sees their own state on a trip: going, waiting with their own position, offered, or none. Put it in `me` with `status` and `position`. I haven't thought about a 'my signups' list. Your call.

**Q18.** Should GET /trips list past trips as well as upcoming ones for members, or only upcoming?

**A.** Upcoming only, soonest first. Past trips only if asked for.

**Q19.** Can regular members see who else is going on a trip (names only), or only counts? Can they see other members' names, phone numbers or emails anywhere, or is that organiser-only (and might that change later)?

**A.** A member with a place sees the others going as first name and initial, like "Mary O.". Phone numbers and full names are for organisers only, because they mustn't get around. A member without a place sees only how many are going. I haven't thought about whether that changes later.

**Q20.** Can an organiser create other organisers (POST /members with organiser true) and demote them, and should there be an endpoint for that now or just room to add one? May an organiser delete themselves or the last remaining organiser?

**A.** I haven't thought about that. Your call.

**Q21.** Can an organiser sign a member up for, or remove them from, a specific trip on their behalf (e.g. someone who phones in or has no email), possibly bypassing the places limit, and should that member be emailed? Should members ever be able to act on someone else's behalf?

**A.** Yes. Some members phone, so an organiser can sign them up or drop them out with `member_id` in the body, and the member gets an email. Members can't act for anyone else. I haven't thought about going past the places limit. Your call.

**Q22.** Should organisers be notified by email when someone signs up, drops out, or a trip fills, or do only members get emails?

**A.** I haven't thought about that. Your call.

**Q23.** If a member cancels very close to the trip start, should anything different happen (e.g. a warning or a note to organisers), or is it the same as any other dropout?

**A.** In the last 24 hours, the freed place isn't handed out automatically. Everyone waiting is emailed and the first to accept gets it, so the seat doesn't go empty.

**Q24.** Must the member email be unique (case-insensitive), should duplicate creation return a 4xx, and may a removed member's email be re-added?

**A.** Yes. Every member has their own address, compared ignoring case and spaces, and a second member with the same address is refused. I haven't thought about re-adding a removed member's address. Your call.

**Q25.** Should members be able to view or edit their own name, phone or email, and what happens to their login if an organiser changes their email?

**A.** I haven't thought about that. Your call.

**Q26.** Should a new member created by an organiser get a welcome email with a login link, or only receive links when they request one?

**A.** I haven't thought about that. Your call.

**Q27.** Which events should trigger an email besides login and reminders (signup confirmed, waitlisted, promoted, dropped out, trip cancelled, trip changed, removed as member), and are there other likely future ones?

**A.** Anyone whose place changes gets told. A member who thought they were going and wasn't told otherwise is what I most want to avoid. Ask me about specifics.

**Q28.** Should trips have extra fields beyond title, start time and places (e.g. description, meeting place, end time, cost, difficulty, member-only vs guests), so the trip record should be extensible?

**A.** I haven't thought about that. Your call.

**Q29.** If the server is stopped, restarted or crashes mid-write, must all trips, signups, waiting lists, sessions, login tokens and pending reminders survive intact, with no reminder sent twice?

**A.** Yes. A sign-up that was confirmed must survive the server being killed, because a lost sign-up strands someone. And each reminder goes out exactly once, restart or not.

**Q30.** Is it acceptable to store login tokens and sessions only as hashes on disk, and to make the data files readable only by the server's user?

**A.** That's up to you.

**Q31.** Should emails and reminders avoid including other members' personal details such as phone numbers (only trip title, time and the recipient's own status)?

**A.** Yes. Phone numbers are for organisers only and mustn't get around.

**Q32.** Is it okay to store the member phone number as optional, and to validate email, name and phone formats and lengths and put size limits on all request bodies?

**A.** That's up to you.

**Q33.** Is email likely to move later to a real mail service (SMTP or an API) instead of outbox files, so delivery should sit behind a swappable interface?

**A.** Yes, the club will move to a mail service later. Make it swappable by a setting, `MAIL_SENDER`, naming a Python module with `send(message)`. The default writes to the outbox.

**Q34.** Should email wording be easy for organisers to edit (e.g. templates in a config file), or is fixed text in code fine?

**A.** Easy to edit. Put one file per kind of mail under `templates/`, because the secretary will want to reword them.

**Q35.** Is the club likely to outgrow single-file JSON storage (e.g. move to a database), so storage should be hidden behind a replaceable layer, or are simple files fine for about 200 members?

**A.** That's up to you.

**Q36.** Should the server keep a log of outgoing emails and errors beyond the outbox files, and does the outbox need cleaning up or archiving over time?

**A.** I haven't thought about that. Your call.

**Q37.** What time zone is 'club time' for the 09:00 reminder (for example Europe/London, which changes with daylight saving)? Should it follow daylight saving, should times in emails be shown in that zone, and might it differ per trip or change later?

**A.** The club's own time zone, set once in `DATA_DIR/config.json` as `timezone`, an IANA name, and `Europe/London` if it's missing, so it follows daylight saving. Every time sent or shown uses that zone, written as 24-hour `HH:MM`. It's one zone for the whole club, not per trip, because everyone is in one place and 9:00 must mean 9:00.

**Q38.** In the last 24 hours before a trip, when a place is freed, should every waiting person get the 'first to accept' email and see their status as 'offered'? How long does the offer stay open (until someone takes it, or until the trip starts)? If several people accept at nearly the same time, is strict arrival order at the server fine? Should the later person get a clear plain-sentence refusal that the place is taken (or that there is no free place), and should the others be told once it is taken? Does ignoring the offer affect a person's waiting position (my assumption: they keep their position)?

**A.** Yes, everyone waiting gets the email, and their status shows as offered. The offer stays open until the trip starts. If a place is still empty a set number of hours before the start, the organisers are emailed; that's `empty_place_alert_hours`, 6 unless changed. If two accept at once, exactly one gets it, by arrival, and that's fine. Anyone who accepts after that is told plainly the place has gone, a repeat accept by the winner still succeeds, and everyone else who got the offer is emailed that it's gone. I haven't thought about whether ignoring the offer affects their position. Your call.

**Q39.** In the last 24 hours, if a place is free and people on the waiting list have been emailed, should a new member signing up go behind them on the waiting list or be able to take the free place directly? Should that trip show as full to members?

**A.** I haven't thought about that. Your call.

**Q40.** When an organiser raises the number of places (especially inside the last 24 hours), should the new places go to 'first to accept' or to automatic promotion in order? When places are lowered below the number going, should freed places go to the waiting list only once the going count falls below the new limit?

**A.** When places go up, waiting people move up by the normal rules, with an email each, and inside the last 24 hours the normal rule is first to accept. When places are cut below the number going, nobody is moved up until the number going falls below the new limit.

**Q41.** When an organiser signs a member up or drops them from a trip, should the same rules apply as for members (promotion, the 24-hour offer)? Should the organiser be able to sign someone up beyond the places limit, or should the member go on the waiting list (my default)? May they sign up or drop a switched-off member? Should the promoted person be emailed as normal, and should the dropped person get an email?

**A.** An organiser can sign a member up or drop them out with `member_id` in the body, and that member gets an email. A place freed that way moves up as usual, and whoever moves up is emailed. Earlier I said going past the places limit is your call, and it still is. I haven't thought about switched-off members. Your call.

**Q42.** When a switched-off (removed) member's address is added again later, should the old record be reactivated with its history, or should a new member with a new id be created? Should that member's login links and already-issued sessions be rejected immediately when they are switched off?

**A.** I haven't thought about re-adding a removed member's address. Your call. A switched-off member can't log in at all, so no, their links and sessions shouldn't let them in.

**Q43.** Should an organiser be able to make another member an organiser or take that away (and only organisers, never a member for themselves)? May an organiser demote or switch off themselves or the last remaining organiser (my plan: refuse)?

**A.** I haven't thought about that. Your call.

**Q44.** When an organiser changes a trip's start time, title or places, or moves it into or out of the last-24-hours window, should going and waiting members be emailed, and should the reminder move with the new time (re-sent only if not already sent)?

**A.** I haven't thought about that. Your call.

**Q45.** Should signups to a cancelled trip be refused with a plain message, and is there any signup deadline or opening date before the start? Should a member who dropped out be able to sign up again, going to the back of the waiting list if the trip is full?

**A.** I haven't thought about cancelled trips or a deadline. Your call. Yes, someone who dropped out can sign up again, and if the trip is full they join the end of the waiting list like anyone else.

**Q46.** If an email can't be delivered (for example the mail service is down), should the sign-up or place change still stand with the email retried (my plan), or should the change be refused?

**A.** The sign-up or change still stands, because it mustn't be lost just because the mail service is down. Keep the failed mail, and let organisers list the failures at `GET /mail/failures`. Retrying is your call.

**Q47.** Should organisers get emails when someone signs up, drops out or a trip fills up, or should only members ever get emails (my default: no organiser emails, they check the list)?

**A.** I haven't thought about that. Your call.

**Q48.** Should a newly created member automatically get a welcome email with a login link, or only get one when they request it (my plan)?

**A.** I haven't thought about that. Your call.

**Q49.** Should members be able to edit their own name or phone (not email), and see a list of their own sign-ups, or should only organisers change member details (changing an email invalidates old login links but keeps sessions)?

**A.** I haven't thought about that. Your call.

**Q50.** What may members see of each other: only 'first name + initial' on trip details, with full names, phone numbers and email addresses visible to organisers only? Should outbox files and logs avoid recording tokens beyond the login email itself?

**A.** A member with a place sees the others going as first name and initial, like "Mary O.". Full names, phone numbers and addresses are for organisers only, because phone numbers mustn't get around. A member without a place sees only how many are going. I haven't thought about what goes in outbox files and logs. Your call.

**Q51.** Is it fine that a rate-limited login-link request (over three per hour) returns the same 200 as normal, so the limit does not reveal who is a member? Should the 7-day link, 90-day session and 3-per-hour limit be config values, alongside reminder_days, reminder_hour and the 24-hour threshold, and should config be read at start-up or picked up without a restart? Do you expect later changes such as other timed rules, trip types, extra roles, extra member fields, waiting-list reordering, CSV import/export, per-language email templates, or webhooks rather than polling?

**A.** Yes, the reply is exactly the same when the limit is hit, so nobody can find out who's a member. As I said before, I haven't thought about making the link and session times configurable. Your call. The config is read at start. I haven't thought about those later changes. Your call.
