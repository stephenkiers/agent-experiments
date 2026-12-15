# Questions put to the client, and the client's answers

**Q1.** When a place opens up (a member drops out, or an organiser increases the places), should the first waiting person be promoted automatically and emailed, with no confirmation step, or should an organiser or the member confirm?

**A.** Automatically, no confirmation step. The first person waiting gets the place and is emailed, because it's fair and it's no work for the organiser. Same when an organiser raises the places: people move up by the normal rule, with mail.

**Q2.** If an organiser lowers a trip's places below the number already going, should existing members keep their places (trip simply over-full), should the most recent sign-ups be bumped to the waiting list (with an email), or should the change be refused?

**A.** Nobody loses their place. The trip is just over-full and takes no more sign-ups until it's back below the limit, and the organiser sorts it out. The tool doesn't throw anyone off a trip by itself.

**Q3.** When an organiser deletes a member, should their places be released (promoting the next waiting person), their waiting spots removed, and their login and sessions stop working immediately?

**A.** Don't delete them, switch them off. They can't log in, their places on future trips are freed and passed on to whoever is waiting, and past trips still show them. The club wants its trip history. They don't get an email about it.

**Q4.** Should members be able to see who else is going on a trip (names, phones, emails), or only organisers, as the contract suggests?

**A.** A member who has a place sees the others going as first name and initial, like "Mary O.", in a `going` list of `{"name": ...}`. Phone numbers and full names are for organisers only. A member without a place only sees how many are going. Phone numbers must not get around.

**Q5.** Should members see their own status on a trip (going/waiting, and waiting position), plus counts such as places taken and the size of the waiting list?

**A.** Yes to their own status. Put it under `me` with a `status` of going, waiting, offered or none, plus `position` when they're waiting. They don't get the length of the waiting list or who's on it. Organisers see all of that.

**Q6.** How long should a login link stay valid and should it be single-use? How long should a session last before the member must log in again (e.g. 15 min to 1 hour for links, 30 days for sessions)?

**A.** The link works for 7 days and can be used more than once. Staying logged in lasts 90 days. Members open mail days late and click twice, and there's nothing here worth stealing.

**Q7.** If someone requests a login link for an email that isn't a member, should the server reply identically to a known member (200, nothing sent) so membership can't be probed, or return an error?

**A.** Give the same reply either way, same status and same body. Otherwise anyone can find out who's in the club.

**Q8.** Can organisers create other organisers (POST /members with organiser true), and can an organiser later be demoted or removed (including themselves)? Should removing the last organiser always be refused so the club is never locked out?

**A.** I haven't thought about that. Your call.

**Q9.** When a trip is cancelled, should everyone going or waiting be emailed, and should further sign-ups be refused?

**A.** Yes, email everyone who's going or waiting. The trip stays in the list marked `cancelled: true` instead of vanishing, because a trip that disappears makes people phone. Whether to refuse further sign-ups: I haven't thought about that. Your call.

**Q10.** Should GET /trips show past and cancelled trips (cancelled ones marked as such), or only upcoming active ones, and in what order?

**A.** Soonest first, and past trips left out unless someone asks for them. Cancelled ones stay in the list, marked cancelled.

**Q11.** How long before a trip should the reminder go out (e.g. 24 or 48 hours, as a single configurable setting), and should it go only to people who are going or also to those on the waiting list?

**A.** One reminder, 2 days before, at 09:00 club time, only to people with a place, and it says how to drop out. Two days leaves time to fill a freed place before the last-24-hours rule starts. Keep the numbers in config as `reminder_days` and `reminder_hour`.

**Q12.** If an organiser changes a trip's start time, should going and waiting members be emailed, and should the reminder move to the new time (including sending a new one if a reminder was already sent)?

**A.** I haven't thought about that. Your call.

**Q13.** Should signing up for a trip that has already started or been cancelled be refused with a 4xx error?

**A.** Yes, refuse a sign-up once the trip has started, with a plain message a member could read. For cancelled trips I haven't thought about it. Your call.

**Q14.** If a member signs up for a trip they are already going on or waiting for, should that be an error or should it just return their current status?

**A.** Not an error. Return 200 with their current state, the same place or the same waiting position, and take no second place. They click twice, and an error makes them phone.

**Q15.** When the server restarts (crash, redeploy, reboot), should everything survive exactly as it was: trips, sign-ups, waiting-list order, sessions, and which reminders were already sent (so nobody gets one twice)?

**A.** Yes. A sign-up that was confirmed must survive the server being killed, because a lost sign-up strands someone. Each reminder goes out exactly once, restart or not.

**Q16.** If the server was down when a reminder was due, should it send the missed reminder on restart as long as the trip hasn't started, or skip it?

**A.** Send it, once. Each reminder goes out exactly once, even if the server was down or the clock jumped past the time.

**Q17.** Which events should trigger an email (sign-up, waitlisted, promoted, drop-out, trip changed, trip cancelled, member removed)? Should members get a confirmation of their own sign-up or drop-out, or only emails for changes they didn't make? Is 'all of them' a fine default, kept as a configurable list?

**A.** The one that matters most is that when someone gets a place off the waiting list, they're emailed. Ask me about specifics.

**Q18.** Should a member be able to sign up or drop out only for themselves, or can organisers sign members up or remove them on a member's behalf (e.g. people without email or phone contact)?

**A.** Organisers can sign a member up or drop them out on their behalf, and the member is emailed. Some members phone. The organiser's request carries `member_id`. A member can't do that for someone else.

**Q19.** Can organisers also sign up for trips as ordinary members?

**A.** I haven't thought about that. Your call.

**Q20.** Should login requests be rate-limited per email or address (e.g. max 5 per hour) to prevent email flooding and guessing?

**A.** Yes, at most 3 login links per email address per hour, counting addresses that aren't members too. After that no mail goes out, but the reply looks the same. It stops someone filling a member's inbox.

**Q21.** Should member emails be case-insensitive and unique, so adding a duplicate is refused?

**A.** Yes. Every member has their own address. Compare addresses ignoring case and spaces, and refuse a second member with the same one.

**Q22.** Should a trip have limits on places (e.g. at least 1), and should creating a trip with a start time in the past be refused?

**A.** I haven't thought about that. Your call.

**Q23.** When a member is removed, should their personal details be erased while trip history is kept (without personal details), or should past history be kept in full?

**A.** Keep past history in full. A removed member is switched off, not deleted, and past trips still show them. The club wants its trip history.

**Q24.** Should a member on the waiting list be told when their position changes because someone ahead dropped out, or only when they actually get a place?

**A.** I haven't thought about that. Your call.

**Q25.** Should a member who drops out and signs up again go to the back of the waiting list, and is there a cut-off after which dropping out is not allowed?

**A.** Yes, they go to the back. Once the trip has started it's too late to drop out. Refuse it with a plain message saying the trip has started, and keep them listed as going.

**Q26.** If someone signs up after the reminder time has already passed, should they still get a reminder straight away?

**A.** Yes. If they get a place after the reminder time has passed, send them the reminder straight away, once.

**Q27.** Is it OK for a member to sign up for several trips that overlap in time?

**A.** I haven't thought about that. Your call.

**Q28.** How long should personal data and old outbox emails be kept (e.g. delete details after a trip ends), or should nothing be deleted?

**A.** I haven't thought about that. Your call.

**Q29.** Should I keep an audit log of organiser actions (who created or removed members, changed or cancelled trips) in DATA_DIR, containing member IDs but no phone numbers?

**A.** Yes. Record anything an organiser does for someone else, or to a trip, with who and when, and let organisers read it at `GET /log`. Each entry has `at`, `by`, `action`, `member` and `trip_id`, with `by` and `member` as email addresses. When a member says "I never dropped out", someone has to be able to check.

**Q30.** Do you want any log output or an admin way to see failed or unsent emails, or is the outbox folder plus a simple stdout log enough?

**A.** If a mail fails to send, the action still goes through and the failed mail is kept. Organisers can list failures at `GET /mail/failures`. A sign-up must not be lost because the mail service is down.

**Q31.** Is email the only notification channel for now, or might SMS or other channels be added later (so sending stays behind a replaceable interface)?

**A.** Make how mail is sent swappable by a setting, `MAIL_SENDER`, naming a Python module with `send(message)`. The default writes to the outbox. The club will move to a mail service later. I haven't thought about SMS.

**Q32.** Do you expect the data store to move to a real database later, or to be shared by several server processes? If not, JSON files behind a swappable storage layer are fine.

**A.** That's up to you.

**Q33.** Do you anticipate other trip details later (location, cost, difficulty, sign-up deadlines, guests/plus-ones) that I should leave room for in the trip record?

**A.** Guests, yes. A member may bring one named guest per trip, sent as `guest_name`, and the guest takes a place. Partners come along, and more than one would crowd members out. I haven't thought about the other details.

**Q34.** When a member signing up with a guest needs two places but only one is free, what should happen: the member gets the place and the guest waits, both wait, or the sign-up is refused? And on the waiting list, if the first person has a guest and only one place frees up, should they be skipped for the next single person, or should the place be held until two are free (so later singles never jump ahead)?

**A.** A member and their guest are one booking, so if only one place is free they both wait together. The guest never holds a place on their own. On the waiting list, yes, skip them: when one place frees with a pair first in line, the next single behind them gets it, and the pair stays first. An empty seat is worse than a skipped turn.

**Q35.** Is a guest a separate place or one all-or-nothing unit with the member? If the member drops out, does the guest go too (one place freed or two)? Can a member add, change or remove their guest after signing up, or only at sign-up time, and can the guest be dropped alone? Should the maximum guests per member be a single setting (`max_guests`, default 1) in case it changes later?

**A.** One unit. The guest comes with the member as one booking and counts as two in `places_taken`. If the member drops out, the guest goes too, so two places free up. A member can add a guest later by signing up again with `guest_name`. I haven't thought about changing the guest or dropping the guest alone, so that's your call. The limit is already a setting, `guest_limit` in config.json, set to 1.

**Q36.** Your answers list 'offered' as a status, but promotion is automatic with no confirmation. Is 'offered' ever used, or are the only statuses going, waiting and none?

**A.** It's used. In the last 24 hours before a trip, a freed place isn't given out automatically. Everyone waiting is emailed and shown as offered, and the first to accept with `POST /trips/{id}/accept` gets it. Someone moved up an hour before the start may never see the email, and the seat goes empty.

**Q37.** What exactly is the 'last-24-hours rule' you mentioned? Is it something to build now (for example drop-outs refused, or allowed but flagged to organisers, within 24 hours of the start), or just background for a later club policy? Does anything change for sign-ups or promotions in that window?

**A.** It's for now, and it's about who gets a freed place, not about refusing drop-outs. From 24 hours before the start, a freed place isn't handed to the first person waiting. Everyone waiting is emailed and the first to accept gets it. The hours are `late_window_hours` in the config. I haven't thought about sign-ups in that window, so that's your call.

**Q38.** Should an organiser be able to sign a member up for a full trip (jumping the queue or going over the limit), or does an organiser's sign-up follow the same full/waiting rules as a member's?

**A.** I haven't thought about that. Your call.

**Q39.** When a trip is cancelled, should sign-ups be refused with a plain message and drop-outs be treated as harmless? (This is my plan.)

**A.** I haven't thought about that. Your call.

**Q40.** If an organiser disables the last remaining organiser (or themselves), should that be refused so the club is never locked out?

**A.** I haven't thought about that. Your call.

**Q41.** Can members change their own name, phone or email, or only organisers? If an email address changes, should old login links stop working?

**A.** I haven't thought about that. Your call.

**Q42.** Should organiser lists of going and waiting people show each person's email as well as name and phone, or is email kept out of every trip reply? Can an organiser read a member's phone or email through any other call, or is the trip list the only place phone numbers appear?

**A.** Phone numbers and full names are for organisers only, so members never see them. Phone numbers must not get around. Whether organisers also see email addresses, or can read phones anywhere else, I haven't thought about. Your call.

**Q43.** A member's guest has a name but no account. Who may see the guest's name: only organisers, or also members who have a place on that trip (for example 'Guest of Mary O.')?

**A.** Organisers see it as `guest_name` on the entry in their `going` and `waiting` lists. Whether members with a place see the guest, I haven't thought about. Your call.

**Q44.** Should GET /log also record members' own sign-ups and drop-outs (who, when, which trip), or only organiser actions? The 'I never dropped out' check needs both, but it means keeping a record of every member's activity.

**A.** The log is for things an organiser does for someone else, or to a trip, with who and when. That's what I need for the "I never dropped out" check. Whether to also log members' own sign-ups and drop-outs, I haven't thought about. Your call.

**Q45.** Which time zone is 'club time' for the 09:00 reminder (for example Europe/London)? Should it follow daylight saving, be a setting (`club_timezone`), and also be the zone for dates and times shown in emails?

**A.** Europe/London unless the club sets it otherwise. Put it in config.json as `timezone`, an IANA name, so it follows the clocks. Use it for every time we send or show, written as 24-hour HH:MM. Everyone's in one place, so "9:00" has to mean 9:00.

**Q46.** Which events should send email? I propose email on every change affecting a member (sign-up, waitlisted, promoted, removed by an organiser, trip time or title changed, trip cancelled), with the list of events kept in config so it can be trimmed. Should waiting members be emailed only when they get a place, not on every position change (my plan)? Should the email wording live in editable templates so the club can change it without code changes?

**A.** The one that matters most is that someone who gets a place off the waiting list is emailed. I haven't thought about position changes or keeping an event list in config, so those are your call. Yes to templates: put the wording of each kind of mail in its own file under `templates/`, so the secretary can reword it without touching code.

**Q47.** When an organiser changes a trip's start time, may I email going and waiting members and move the reminder to the new time, sending it again if one was already sent for the old time? I plan to unless you object.

**A.** I haven't thought about that. Your call.

**Q48.** If an email fails to send, should the server retry automatically (and for how long), or just keep it in GET /mail/failures? Should organisers be able to clear or mark a failure as handled, or is a read-only list enough? Since a failed login-link email would expose the link (and so a way into that member's account), should I hide the link in kept failures?

**A.** The action still goes through, and the failed mail is kept and listed at `GET /mail/failures`. A sign-up mustn't be lost because the mail service is down. I haven't thought about retries, marking failures as handled, or hiding the link, so those are your call.
