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

**Q52.** Who will run and maintain this server in two years (you, a volunteer, a hosting company), and if that person changes, what must they be able to do without a developer: back up and restore the data, upgrade the server, or reset the first organiser's access?

**A.** I haven't thought about who runs it or about upgrades and resetting access. Your call. What matters is that the club can leave: an organiser can take everything out as one JSON file with `GET /export`, and a new server started with `IMPORT_FILE` comes back from it whole.

**Q53.** If the club later wants to leave this system, or a member asks what the club holds on them, must you be able to export all members, trips and sign-up history, and to erase a member's personal details completely despite the history rule?

**A.** Yes to exporting. An organiser gets everything as one JSON file from `GET /export`, including the organiser log and the failed mail, because the club must be able to leave. I haven't thought about erasing a member's details completely. Your call.

**Q54.** Is it likely that another club, or another section of your club with its own members and organisers, will share this service, so that data, config, time zone and email templates must be kept separate per group?

**A.** I haven't thought about that. Your call.

**Q55.** Will other programs (a website, a calendar feed, a chat or messaging tool, or the club's membership or payment system) need to read trips or sign-ups, or be told when something changes, and should they use a separate access key instead of a member login?

**A.** I haven't thought about that. Your call.

**Q56.** Might membership grow well beyond 200, or trips become much more frequent or larger (hundreds of places), and is there a size at which it must still work without changes?

**A.** I haven't thought about that. Your call.

**Q57.** Do you expect members who have no email address, who share one address, or who want texts or other messages instead of email, so that members must be able to be reached by another channel?

**A.** Every member has their own address. A second member with the same address is refused, and addresses are compared ignoring case and spaces. I haven't thought about members with no email or about texts. Your call.

**Q58.** Might some trips later cost money, have a deposit or cancellation cut-off, or need extra details from members (emergency contact, medical or dietary notes), and how long may such personal data be kept?

**A.** Money and reservations are the trip organiser's business, not the product's. I haven't thought about extra details like emergency contacts or how long to keep them. Your call.

**Q59.** Do you expect members or organisers who prefer another language, or trips in another time zone (for example a holiday abroad), so that wording and times must differ per member or per trip?

**A.** Times are one zone for the whole club, not per trip, because everyone is in one place and 9:00 must mean 9:00. I haven't thought about other languages. Your call.

# The plan a developer sent the client, and what the client said

**1.** Signing up for a trip that has been cancelled is refused with a 4xx and a plain sentence saying the trip is cancelled; dropping out of a cancelled trip is also refused the same way.

**Client:** Fine.

**2.** There is no signup deadline other than the trip start; members can sign up right up to the moment the trip starts.

**Client:** Fine.

**3.** Trips can be created only with a start time in the future; a start time in the past is refused with a plain message. Places must be a whole number of at least 1, and a title must not be empty; otherwise the request is refused with a plain message.

**Client:** Fine.

**4.** In the last 24 hours, if a place is free and people are waiting, a new member who signs up does not take it directly; they join the end of the waiting list and are shown as waiting, so people already offered keep their turn. The trip is shown as full to members while waiting people hold the offer.

**Client:** Fine.

**5.** In the last 24 hours, someone who ignores an offer keeps their position on the waiting list, and the position shown to them does not change.

**Client:** Fine.

**6.** Waiting positions are numbered from 1 and close up when someone ahead leaves or is promoted.

**Client:** Fine.

**7.** A member who is offered a place and has been waiting can accept only while the trip has not started; accepting when they are not waiting, or when the trip is not in offer mode, gets a plain refusal. Accepting when they are already going returns 200 with going.

**Client:** Fine.

**8.** When someone accepts an offered place, they are emailed that they are going, and everyone else who got the offer is emailed that the place has gone.

**Client:** Fine.

**9.** If a trip moves into the last 24 hours (by time passing or a start time change) while people wait and a place is free, those waiting are emailed the first-to-accept offer once, at that point.

**Client:** Fine.

**10.** If a place is free for a trip with no one waiting, nothing is sent; the next person to sign up gets it directly as going.

**Client:** Fine.

**11.** The 24-hour rule applies to every freed place: if two places free up in the last 24 hours, two people can accept, and the offer email says how many places are open.

**Client:** Fine.

**12.** When an organiser lowers the places below the number going, everyone keeps their place, the trip is shown as full, new signups go on the waiting list, and the organiser who made the change gets the changed trip back in the reply; no member is emailed about it.

**Client:** Fine.

**13.** Places must be a whole number of at least 1 when changed; changing places to 0 or a negative number is refused with a plain message.

**Client:** Fine.

**14.** When an organiser changes a trip's start time or title, everyone going or waiting is emailed what changed, using the new details shown in club time.

**Client:** Fine.

**15.** If a trip's start time is moved, the reminder moves with it to two days before the new start at 09:00 club time; if the reminder for that trip was already sent and the new reminder time is still in the future, it is sent again once at the new time, and if the new reminder time has already passed no second reminder is sent.

**Client:** Fine.

**16.** If a trip is created, or moved, so that the reminder time has already passed, people who have a place get the reminder immediately, once, and anyone who later gets a place gets it at once as well.

**Client:** Fine.

**17.** A start time moved into the past is refused with a plain message; a cancelled trip cannot be changed and any change is refused with a plain message saying it is cancelled.

**Client:** Fine.

**18.** Cancelling a trip that is already cancelled returns 200 and sends no further emails.

**Client:** Fine.

**19.** A cancelled trip is not reminded, and its waiting list and going list stay visible to organisers as they were at the time of cancelling.

**Client:** Fine.

**20.** Reminder emails say the trip title, the start time in club time, and how to drop out, and contain no other member's details.

**Client:** Fine.

**21.** Reminders are sent only for trips that are not cancelled and have not yet started.

**Client:** Fine.

**22.** Switching off a member who has places on future trips frees those places and passes them on by the usual rules, including the 24-hour offer, and removes them from waiting lists; past trips keep them in the history.

**Client:** Fine.

**23.** A switched-off member's sessions and login links are rejected at once with a plain message, and a login request for their address gets the same 200 as a stranger and no email.

**Client:** Fine.

**24.** Deleting a member that is already switched off returns 200 and does nothing more; deleting a member id that does not exist is refused with a 404 and a plain message.

**Client:** Fine.

**25.** Re-adding the address of a switched-off member creates a new member with a new id, and the old record keeps the history; the address is then used by the new member only.

**Client:** Fine.

**26.** An address belonging to an active member is refused as a duplicate with a 4xx and a plain message, even if the case or spaces differ.

**Client:** Fine.

**27.** Member emails are stored trimmed and lower case for matching; a request is refused if the email is not a plausible address, or the name is empty, with a plain message.

**Client:** Fine.

**28.** Phone is optional on member creation; if it is missing it is stored as empty and shown as empty to organisers.

**Client:** Fine.

**29.** An organiser can make another organiser by creating a member with organiser true; there is no way yet to promote or demote an existing member.

**Client:** Fine.

**30.** An organiser cannot switch themselves off, and the last remaining active organiser cannot be switched off; both are refused with a plain message.

**Client:** Fine.

**31.** A new member does not get a welcome email; they get a login link only when they ask for one.

**Client:** Fine.

**32.** A login link that is expired or unknown is refused with a 4xx and a plain sentence saying the link has run out or is not recognised, and asking them to request a new one.

**Client:** Fine.

**33.** Each login request makes a new link and older links keep working until they expire after 7 days.

**Client:** Fine.

**34.** The 90-day session and 7-day login link lengths are fixed in the config file alongside the other settings, with the defaults used if they are missing.

**Client:** Fine.

**35.** The login rate limit counts requests in a rolling hour for each address, ignoring case and spaces, and a request over the limit gets the same 200 and no email.

**Client:** Fine.

**36.** A call with no session, a bad session or an expired session is refused with 401 and a plain message; a member calling an organiser-only endpoint is refused with 403 and a plain message.

**Client:** Fine.

**37.** Members see only their own state in `me` on each trip, and there is no separate list of their sign-ups.

**Client:** Fine.

**38.** GET /trips returns upcoming trips, soonest first, including cancelled upcoming ones marked cancelled; past trips are included only when asked for with `?past=1`, which returns past and upcoming trips together.

**Client:** Fine.

**39.** Members cannot edit their own name or phone; only organisers can change member details, and there is no endpoint for it yet.

**Client:** Fine.

**40.** A trip is returned with `cancelled` true or false, and `me` for members, and a member who has a place also sees `going_names` as first name and initial for the others, while a member without a place sees only `places_taken`.

**Client:** Call it `going`, not `going_names`. It's a list of entries like `{"name": "Mary O."}`, and only a member with a place gets it.

**41.** A name with a single word is shown as that word alone, and a name with several words is shown as the first word and the initial of the last word with a full stop.

**Client:** Fine.

**42.** When an organiser signs a member up or drops them out of a trip with `member_id`, the same rules apply as for members, including a full trip putting the member on the waiting list rather than going past the places limit.

**Client:** Fine.

**43.** An organiser cannot sign up or drop out a switched-off member, or an unknown member id; the call is refused with a plain message.

**Client:** Fine.

**44.** A member who tries to sign up or drop out with a `member_id` for someone else is refused with 403 and a plain message.

**Client:** Fine.

**45.** Organisers are not emailed when someone signs up, drops out or the trip fills; the only mail they get is the empty-place alert, sent once per trip when a place is still empty `empty_place_alert_hours` before the start, and it goes to every active organiser.

**Client:** The empty-place alert goes to the trip's contacts, the organisers listed in the trip's `contacts`, not to every organiser. They're the ones looking after that trip.

**46.** The empty-place alert is not sent for cancelled trips or when no place is empty at that time, and if the clock jumps past that time it is sent once if a place is still empty.

**Client:** Fine.

**47.** Every sign-up, waiting, promotion, offer, dropout, cancellation and place change email to a member says the trip title and start time in club time and their own status only, with no other member's phone or name.

**Client:** Fine.

**48.** A member who signs up gets a confirmation email saying going or waiting with their position, and a member who drops out gets an email confirming it; organisers acting for a member trigger the same emails.

**Client:** Fine.

**49.** Dropping out of a trip where the member is waiting just removes them from the list, and those behind them move up one; nobody is emailed except the person who dropped out.

**Client:** Fine.

**50.** When mail fails to be delivered the change stands, the failed message is kept, and delivery is retried every few minutes until it works, with the failure shown to organisers at GET /mail/failures until it is delivered.

**Client:** Fine.

**51.** GET /mail/failures and GET /export are for organisers only, and members are refused with 403 and a plain message.

**Client:** Fine.

**52.** Outbox files and logs record the login link only in the login email itself; tokens and sessions are stored on disk only as hashes, and data files are readable only by the server's user.

**Client:** Fine.

**53.** Every change is saved to disk before the reply is sent, using write-then-rename so a crash cannot leave a half-written file.

**Client:** Fine.

**54.** Names are limited to 100 characters, titles to 200, phones to 30 and request bodies to 64 KB; anything bigger is refused with a plain message.

**Client:** Fine.

**55.** Bad JSON, a missing field or a field of the wrong type is refused with a 400 and a plain message, and an unknown trip returns 404 with a plain message.

**Client:** Fine.

**56.** When `IMPORT_FILE` is set and DATA_DIR holds no data yet, the server starts from that export; if DATA_DIR already has data the import is ignored and a plain note is written to the log.

**Client:** Fine.

**57.** The export contains members including switched-off ones, trips, sign-ups, waiting lists, the organiser log and failed mail, but not live sessions or login tokens, so everyone logs in again after a move.

**Client:** Fine.

**58.** There is no way yet to erase a member's personal details completely; the export is how the club answers what it holds on someone.

**Client:** Fine.

**59.** The club has one group of members and one set of templates and settings; nothing is kept separate per group, and no other programs get access keys.

**Client:** Fine.

# The names a developer sent the client, and what the client said

**1.** Config file: DATA_DIR/config.json holds login_link_days (whole number, default 7), session_days (whole number, default 90), login_requests_per_hour (whole number, default 3), offer_hours (number of hours before the start when a freed place becomes first-to-accept, default 24) and mail_retry_minutes (whole number, default 5). Missing keys use the defaults, and the file is read once at start-up.

**Client:** Call the 24-hour setting `late_window_hours`, not `offer_hours`. It's the last-24-hours rule, and the committee will want to argue about that number in the config.

**2.** A refused call returns the 4xx status and the JSON body {"message": "<one full plain sentence>", "error": "<short code>"}. The error codes are: bad_request, unauthorised, forbidden, not_found, conflict, too_large.

**Client:** Fine.

**3.** Status codes for refusals: 400 for bad JSON, a missing field, a wrong type or an invalid value; 401 for a missing, bad or expired session and for an expired, unknown or switched-off-member login link; 403 for a role or member_id breach and for a switched-off member; 404 for an unknown trip or member id; 409 for a duplicate email, a trip started or cancelled, an accept where the place has gone, and a change to a cancelled trip; 413 for a body over 64 KB.

**Client:** Fine.

**4.** POST /trips and PATCH /trips/{id} also take an optional `contacts`: a list of member ids, each of an active organiser. If it is missing on creation it defaults to the creating organiser alone. Any other id is refused with 400.

**Client:** Fine.

**5.** Every trip returned carries `cancelled` (true or false) and `me`, in addition to the contract fields. `me` is {"status": "going" | "waiting" | "offered" | "none", "position": <whole number or null>}. `position` is set only for waiting and offered (the person's own place in the queue) and is null for going and none.

**Client:** Fine.

**6.** `starts_at` in every response is ISO 8601 UTC in the form 2027-05-01T08:00:00Z.

**Client:** Show times in the club's own time zone, the `timezone` in the config, not UTC. Everyone is in one place, and 9:00 must mean 9:00.

**7.** `places_taken` is the number of people with a place going. It can exceed `places` after places are lowered.

**Client:** Fine.

**8.** GET /trips/{id} by an organiser also has `contacts` (list of member ids) and `open_places` (places minus places_taken, never below 0). Members do not see `contacts` or the going/waiting lists with phones.

**Client:** Fine.

**9.** GET /trips/{id} and GET /trips for a member with a place on that trip also have `going`: a list of {"name": "Mary O."} entries for the other people going, not including the member. A member without a place has no `going` key at all. For an organiser `going` keeps the contract's {member_id, name, phone} entries.

**Client:** Fine.

**10.** POST /trips/{id}/accept: method POST, a member calls it with body {}. It returns 200 {"status": "going"}, and 200 {"status": "going"} again if they are already going. Otherwise it is refused with 409 and a plain message (place has gone, trip not in offer mode, not waiting, trip started or cancelled). An organiser may pass `member_id` in the body to accept for someone.

**Client:** Fine.

**11.** POST /trips/{id}/signup in the last offer_hours with a free place and people waiting returns 200 {"status": "waiting", "position": n}. For a member already offered the place, signup returns 200 with their current waiting state in the same form.

**Client:** Fine.

**12.** POST /trips/{id}/dropout returns 200 {"status": "none"}, whether or not the member was signed up.

**Client:** Fine.

**13.** POST /trips/{id}/signup, /dropout and /accept take an optional `member_id` (whole number) in the body. Only an organiser may use it. A member who uses it for anyone else is refused with 403. A switched-off or unknown id is refused with 400 and a plain message.

**Client:** Fine.

**14.** PATCH /trips/{id} and POST /trips/{id}/cancel return 200 with the whole changed trip in the organiser form. Cancelling an already cancelled trip returns 200 with the trip and sends nothing.

**Client:** Fine.

**15.** DELETE /members/{id} returns 200 with the body {}.

**Client:** Fine.

**16.** Member ids and trip ids are whole numbers, starting at 1 and increasing, and are never reused.

**Client:** Fine.

**17.** Limits: email up to 254 characters; name up to 100 (non-empty); phone up to 30 (optional, stored as "" if missing); title up to 200 (non-empty); request body up to 64 KB.

**Client:** Fine.

**18.** Mail kinds I add beyond "login" and "reminder": signup_going, signup_waiting, promoted, offer, offer_taken, dropout, removed_by_organiser, trip_cancelled, trip_changed, empty_place_alert.

**Client:** Fine.

**19.** A mail message is a JSON object with to, subject, body and kind. This is what `send(message)` in the MAIL_SENDER module receives, and it is the outbox file content. `send` signals failure by raising any exception. If MAIL_SENDER is unset, the built-in outbox writer is used.

**Client:** Every mail also needs `reply_to`, a list of addresses for the trip's contacts. Members reply to emails, so a person has to get the reply. No no-reply.

**20.** Outbox files are named <sequence number, zero-padded to 8 digits>.json inside DATA_DIR/outbox/.

**Client:** Fine.

**21.** Failed mail is kept in DATA_DIR/failed_mail/ and retried every mail_retry_minutes until `send` succeeds. After it succeeds it leaves GET /mail/failures.

**Client:** Fine.

**22.** GET /mail/failures (organiser only) replies 200 {"failures": [{"to", "subject", "body", "kind", "failed_at", "attempts"}]}, where failed_at is ISO 8601 UTC. When nothing has failed, `failures` is [].

**Client:** Fine.

**23.** Templates: one file per mail kind at templates/<kind>.txt in the repository folder next to server.py. The first line is `Subject: <text>`, then a blank line, then the body. The placeholders are {name}, {title}, {starts_at}, {status}, {position}, {open_places}, {link} and {changes}, and unknown placeholders are left as they are.

**Client:** Fine.

**24.** Times in emails are written in club time in the form YYYY-MM-DD HH:MM (24-hour), for example 2027-05-01 09:00.

**Client:** Fine.

**25.** GET /export (organiser only) replies 200 with one JSON object: {"members": [...], "trips": [...], "signups": [...], "organiser_log": [...], "failed_mail": [...]}. Members include switched-off ones with an `active` flag, and each signup is {trip_id, member_id, status, position, signed_up_at}.

**Client:** Fine.

**26.** Each organiser_log entry is {"at": <ISO 8601 UTC>, "organiser_id": <id>, "action": <word>, "target": <trip or member id>}. It records trip create, change and cancel, member create and switch-off, and sign-ups or drop-outs done for a member. There is no endpoint for it beyond GET /export.

**Client:** Organisers need to read the record directly at `GET /log`, which returns 200 `{"log": [{"at", "by", "action", "member", "trip_id"}]}`, with `by` and `member` as email addresses. When a member says "I never dropped out", someone has to be able to check.

**27.** POST /login/request always answers 200 with the body {} whether or not a mail was sent.

**Client:** Fine.

**28.** POST /login with an expired or unknown token answers 401 with a message that the link has run out or is not recognised and to request a new one.

**Client:** Fine.

**29.** Sessions and login tokens are opaque random strings, stored on disk only as SHA-256 hashes.

**Client:** Fine.

**30.** Data files under DATA_DIR are created readable only by the server's user (mode 0600, folders 0700).

**Client:** Fine.

**31.** Internal layout under DATA_DIR: data.json for members, trips, signups, hashed tokens and sessions, reminder state, and the organiser log; outbox/; failed_mail/. Every change is saved by writing a temporary file and renaming it before the reply.

**Client:** Fine.

**32.** Logs go to standard error, one line each, and never contain tokens or sessions.

**Client:** Fine.

**33.** GET /trips with `?past=1` returns past and upcoming trips together, soonest first; without it, only upcoming trips, soonest first.

**Client:** Fine.

**34.** A trip that is created or has its time moved so that its reminder time has already passed sends the reminder at once, once, to everyone going.

**Client:** Fine.
