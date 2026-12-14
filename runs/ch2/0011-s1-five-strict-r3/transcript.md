# Questions put to the client, and the client's answers

**Q1.** When a place opens up on a full trip, should the first person waiting get it automatically (and be emailed), or be offered it and have to accept within a time limit? If they must accept, how long do they have?

**A.** They get it automatically, and they're emailed to say so. It's fair, and it's no work for the organiser.

**Q2.** Should automatic promotion from the waiting list stop some time before the trip starts (e.g. 24 hours), so nobody is given a place at the last minute?

**A.** Yes, but the reason is different. In the last 24 hours a freed place isn't given to anyone automatically. Everyone waiting is emailed and the first to accept gets it, with `POST /trips/{id}/accept`. Someone moved up an hour before may never see the email, and then the seat goes empty.

**Q3.** Can members drop out right up to the start time, or is there a deadline (e.g. 48 hours before)? If there is one, what happens to someone who needs to cancel after it (refused, told to contact an organiser, or recorded as a late dropout the organisers see)?

**A.** Right up to the start time. There's no earlier deadline.

**Q4.** When do sign-ups close: at the start time, a set time before it, or on a date the organiser chooses? Is there also a date when they open?

**A.** They close when the trip starts. Nobody can sign up for a trip that has already begun. I haven't thought about an opening date. Your call.

**Q5.** If an organiser reduces the places below the number already going, should the change be refused, should the latest sign-ups be moved to the front of the waiting list, or should everyone keep their place with the trip over capacity?

**A.** Everyone keeps their place. The trip is over-full, it takes no more sign-ups, and the organiser sorts it out. The tool doesn't throw anyone off a trip by itself.

**Q6.** When an organiser increases the places, should people on the waiting list be moved up automatically in order and emailed?

**A.** Yes. They move up by the normal rules, in order, and they're emailed.

**Q7.** Can organisers add or remove a member on a trip on their behalf (e.g. after a phone call), including going over the places limit or moving someone up the queue?

**A.** Yes, an organiser can sign a member up or drop them out on their behalf, and the member is emailed. Some members phone. The body carries `member_id`. I haven't thought about going over the limit or jumping the queue. Your call.

**Q8.** Is it strictly first come, first served, or do some members get priority for places (e.g. people who missed out before)?

**A.** First come, first served. Nobody gets priority.

**Q9.** If someone drops out and later signs up again, do they go to the back of the queue like any new sign-up?

**A.** Yes, they go to the back.

**Q10.** Can members bring guests who take up a place, or is it strictly one place per member?

**A.** A member may bring one guest per trip. The guest is named and takes a place. Partners come along, but more than one crowds members out. Send it as `guest_name` on the sign-up.

**Q11.** Is there a limit on how many upcoming trips or waiting lists one member can be on, or any rule against trips that overlap or clash?

**A.** I haven't thought about that. Your call.

**Q12.** How long before a trip should the reminder go out (e.g. 24 or 48 hours), and should there be just one?

**A.** Just one, 2 days before at 09:00 club time. Two days leaves time to fill a freed place before the 24-hour rule starts. Keep the days and hour in the config as `reminder_days` and `reminder_hour`.

**Q13.** Who should get the reminder: only those with a place, or also those on the waiting list and the organisers?

**A.** Only the people with a place. It should tell them how to drop out.

**Q14.** If someone gets a place (by signing up or being promoted) close to or after the reminder time, should they get a reminder straight away, or is the confirmation enough?

**A.** Send them the reminder straight away, once.

**Q15.** If a trip is moved to a new date or time, should those going and waiting be emailed and keep their places, and should a fresh reminder be sent even if one already went out?

**A.** I haven't thought about that. Your call.

**Q16.** Which other changes to a trip (e.g. title or number of places) should email people, apart from those whose own status changes, and should the waiting list be told too?

**A.** I haven't thought about that. Your call.

**Q17.** When a trip is cancelled, should everyone going and waiting be emailed, and can a cancelled trip ever be reinstated?

**A.** Yes, everyone going or waiting is emailed. The trip stays in the list marked `cancelled: true`, because a trip that vanishes makes people phone. I haven't thought about reinstating one. Your call.

**Q18.** Should members get a confirmation email for their own actions (signing up, joining the waiting list, dropping out), or only for changes made by others or automatically?

**A.** I haven't thought about that. Your call.

**Q19.** Should organisers be emailed about anything (e.g. a late dropout, a promotion, a trip filling up or a place left unfilled), and if so, all organisers or just the trip's creator?

**A.** Yes for a place left unfilled. If it's still empty a set number of hours before the start, the trip's contacts are emailed. That's `empty_place_alert_hours` in the config, 6 unless changed. I haven't thought about the others. Your call.

**Q20.** Can ordinary members see who else is going on a trip, or only the number of places taken? If they can, just names, or phone numbers too?

**A.** A member who has a place sees the others going as first name and initial, like "Mary O.", in a `going` list. A member without a place sees only how many are going. Phone numbers and full names are for organisers only, because phone numbers must not get around.

**Q21.** When a member is removed from the club, should they be taken off all upcoming trips (with waiting people moved up), be logged out immediately, and should they or the organisers be emailed?

**A.** They're switched off, not deleted, so they can't log in. Their places on future trips are freed and passed on by the normal rules. The removed member gets no mail. I haven't thought about emailing the organisers. Your call.

**Q22.** Can any organiser manage any trip and add or remove other organisers, or does each trip belong to its creator? Should the first organiser be protected from removal?

**A.** Any organiser can do anything on any trip. Each trip also has a list of contacts, which starts as the organiser who made it and can be changed. I haven't thought about adding or removing organisers, or protecting the first one. Your call.

**Q23.** Do organisers take up a place when they sign up for a trip, the same as any other member?

**A.** I haven't thought about that. Your call.

**Q24.** How long should an emailed login link stay valid, and should it work only once?

**A.** Seven days, and it can be used more than once. Members open mail days late and click twice, and nothing here is worth stealing.

**Q25.** How long should a member stay logged in before needing a new link?

**A.** 90 days.

**Q26.** What time zone should dates and times in emails be shown in (e.g. UK time, including summer time)?

**A.** The club's own time zone, set once, in everything sent and shown, summer time included. Everyone is in one place, so "9:00" must mean 9:00. Put it in the config as `timezone`, with `Europe/London` if it's absent, and write times as 24-hour HH:MM.

**Q27.** Do trips need other details, such as meeting point, description, difficulty, cost, end time or what to bring, to appear in the app and emails?

**A.** I haven't thought about that. Your call.

**Q28.** Do you have an existing list of your roughly 200 members to load in bulk, or will organisers add them one at a time?

**A.** I haven't thought about that. Your call.

**Q29.** Should the trip list show past and cancelled trips (perhaps only to organisers, with cancelled ones marked), or only upcoming ones?

**A.** Past trips are left out unless someone asks for them, and the list runs soonest first. Cancelled trips stay in the list, marked cancelled, so nobody wonders where a trip went.

**Q30.** Should members see their own status on each trip (going, or waiting and at what position)?

**A.** Yes. Each member sees their own state: going, waiting with their own position, offered, or none. Put it in a `me` field with `status`, and `position` when waiting. They aren't shown how long the waiting list is or who's on it.

**Q31.** Do members or organisers need to edit details such as name, phone or email after a member is added?

**A.** I haven't thought about that. Your call.

**Q32.** When a member is removed, should their past trip history be kept or their personal details erased, and can they be added again later with the same email?

**A.** Their history is kept. They're switched off, not deleted, and past trips still show them, because the club wants its trip history. I haven't thought about adding them back later. Your call.

**Q33.** Do you need a record of who actually turned up, or of who dropped out and when, for organisers to look back on?

**A.** Anything an organiser does for someone else, or to a trip, is recorded with who and when, and organisers can read it at `GET /log`. When a member says "I never dropped out", someone has to be able to check. I haven't thought about recording who turned up.

**Q34.** When a new trip is created, should all members be emailed about it?

**A.** I haven't thought about that. Your call.

**Q35.** If a member with a guest is first on the waiting list and only one place frees up (before or during the last 24 hours), should they be passed over for the next person who fits, have the place held until two are free, or be offered one place without the guest?

**A.** They're passed over for now. The next person waiting who fits the one place gets it, and the pair stays first in line until two are free. An empty seat is worse than a skipped turn.

**Q36.** When a member signs up with a guest and only one place is free, should both go on the waiting list, or should the member take the place and the guest wait?

**A.** Both go on the waiting list together. A member and their guest are one booking, and the guest never holds a place on their own.

**Q37.** In the last 24 hours, if a place is free and people are still waiting, can a member who isn't on the list sign up and take it straight away, or is it reserved for those waiting, so that the newcomer must join the list and accept like everyone else?

**A.** I haven't thought about that. Your call.

**Q38.** Can a member who already has a place or is waiting add, remove or rename just their guest without losing their own place or spot in the queue? If they add a guest when the trip is full, what happens to the member and the guest, and do you have a view on what request should do each change?

**A.** Adding a guest later is a second `POST /trips/{id}/signup` with `guest_name`. If the trip is full, it's refused with a plain message and their booking stays as it was, because a guest never waits on their own. I haven't thought about removing or renaming a guest. Your call.

**Q39.** If a place is already free with people still waiting when the 24-hour window begins (for example, one that a member with a guest couldn't fit into), or someone joins the list during that window, should they also be emailed the offer and be able to accept?

**A.** I haven't thought about that. Your call.

**Q40.** Should the unfilled-place alert go out for any empty place, including on a trip that never filled and has nobody waiting, or only when a place was given up and not taken, or when people are waiting?

**A.** The alert is for a place that's still empty at that point before the start. The trip's contacts get one email, and the hours are `empty_place_alert_hours`. I haven't thought past that. Your call.

**Q41.** If the alert time has already passed and a place then becomes empty before the start (including one that was filled and freed again), should the contacts be emailed straight away, or only ever once at the set time?

**A.** I haven't thought about that. Your call.

**Q42.** Should the log (`GET /log`) also record members' own sign-ups and dropouts, and automatic moves off the waiting list, so that a claim like "I never dropped out" can be checked?

**A.** The log is for things an organiser does for someone else, or to a trip. I haven't thought about adding members' own sign-ups and dropouts, or the automatic moves. Your call.

**Q43.** How should guests appear in the `going` and `waiting` lists (for example, a `guest_name` field on the member's entry, "Sam P." or "Mary O.'s guest")? Should organisers see the guest's name alongside the member who brought them, and should members with a place see guests too, with full name or first name and initial?

**A.** In an organiser's `going` and `waiting` lists, the guest goes on the member's entry as `guest_name`, so organisers see who brought them. I haven't thought about whether members with a place see guests. Your call.

**Q44.** How should a trip's contacts be read and set through the service (for example, a `contacts` list of member ids on `PATCH /trips/{id}`), is that what you or your screen builder expect, and must contacts be organisers?

**A.** Yes. A trip has `contacts`, a list of organiser member ids, set with `PATCH /trips/{id}`. It starts as the organiser who made the trip, and contacts are chosen from the organisers.

**Q45.** How should the screens ask for past trips (for example, `GET /trips?past=true`), and should that return past trips only, or past and upcoming together?

**A.** Past trips are left out unless someone asks for them. I haven't thought about how they're asked for or what comes back with them. Your call.

**Q46.** What shape should `GET /log` return: what key holds the list, and what field names should be used for who, when, what, which trip and which member?

**A.** It returns `{"log": [...]}`, and each entry has `at`, `by`, `action`, `member` and `trip_id`. `by` and `member` are email addresses.

**Q47.** Where should the settings (`timezone`, `reminder_days`, `reminder_hour`, `empty_place_alert_hours`) live: do you have a file name, folder and format in mind, for example JSON in `DATA_DIR/config.json`?

**A.** Yes, JSON in `DATA_DIR/config.json`, read at start, and every key is optional. The numbers will be argued about at the next committee meeting, so they shouldn't be in the code.
