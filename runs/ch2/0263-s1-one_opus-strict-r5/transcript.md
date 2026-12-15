# Questions put to the client, and the client's answers

**Q1.** When a place frees up on a full trip (someone drops out, or places are increased), should the first person on the waiting list be moved into the place automatically, or offered it and given time to accept?

**A.** Moved in automatically, and they get an email saying so. It's fair and it's no work for the organiser.

**Q2.** How long before a trip should the reminder email go out (e.g. 24 hours before starts_at), and should it go only to people going, or also to those still waiting?

**A.** Two days before, at 09:00 club time, set as `reminder_days` and `reminder_hour` in the config. Only people with a place get it, and it tells them how to drop out. Two days leaves time to fill a freed place.

**Q3.** If an organiser reduces a trip's places below the number already going, what should happen: refuse the change, or move the most recent sign-ups back to the front of the waiting list?

**A.** Neither. Nobody is removed. The trip is just over-full and takes no more sign-ups, and the organiser sorts it out. The tool doesn't throw anyone off a trip by itself.

**Q4.** Until when can members sign up or drop out: right up to the start time, until some cut-off before it, or never after it has started?

**A.** Right up to the start time, and not after. Once it has started, a drop-out is refused with a plain message saying the trip has started, and they still show as going. Nobody joins part-way either.

**Q5.** When an organiser moves a trip's start time, should the people going and waiting be emailed, and should a reminder that was already sent go out again for the new time?

**A.** I haven't thought about that. Your call.

**Q6.** When a trip is cancelled, should everyone going and waiting be emailed, and should the trip still appear in GET /trips (marked cancelled) or disappear?

**A.** Yes, everyone signed up or waiting is emailed. The trip stays in the list marked `cancelled: true`. A trip that vanishes makes people phone.

**Q7.** When a member is deleted, what happens to their trip places: free them (promoting the waiting list as usual), and should they be told by email?

**A.** They're not deleted, they're switched off so they can't log in. Their places on future trips are freed and passed on the usual way. They don't get an email.

**Q8.** Should a deleted member's past sign-up history be kept for the club's records, or erased completely?

**A.** Kept. They're switched off, not deleted, and past trips still show them. The club wants its trip history.

**Q9.** How long should a login link stay valid, and can it be used only once?

**A.** Seven days, and it can be used more than once. Members open mail days late and click twice, and nothing here is worth stealing.

**Q10.** How long should a login session last before the member has to request a new link?

**A.** Ninety days.

**Q11.** If someone requests a login link for an email address that isn't a member, should the call still answer 200 (so nobody can find out who's a member) and simply send nothing?

**A.** Yes. Give exactly the same reply, same status and body, whether or not the address is a member, and send nothing to a stranger. Otherwise anyone can find out who's in the club.

**Q12.** Should organisers also be able to sign up for trips themselves as ordinary walkers?

**A.** I haven't thought about that. Your call.

**Q13.** Which emails should members get exactly: confirmation on signing up (going or waiting), on dropping out, on being moved from waiting to going, on trip changes and cancellation — any you'd rather leave out?

**A.** The one that matters most is that anyone moved off the waiting list into a place gets an email. Nobody should be going without knowing it. Ask me about specifics.

**Q14.** Should organisers get an email when something happens on their trips (e.g. someone drops out close to the start), and if so, which organiser — the one who created the trip, or all organisers?

**A.** I haven't thought about which events should trigger one. Anything meant for a trip's organisers goes to that trip's `contacts`, though. That starts as the organiser who made it and can be changed, and it falls back to the `club_contact` in the config if nobody's left.

**Q15.** If someone drops out from the waiting list, is that allowed the same way as dropping out of a place, with everyone behind them moving up?

**A.** Yes, they can leave the waiting list. Everyone behind them closes up, with no gaps in the order.

**Q16.** Should GET /trips list all trips including past ones, or only upcoming ones, and in what order?

**A.** Upcoming trips only unless past ones are asked for, soonest first.

**Q17.** Should a member viewing a trip see their own status (going / waiting and position), and should they see anyone else's names?

**A.** Yes, they see their own state in `me`: going, waiting with their `position`, offered, or none. If they have a place they see the others going as first name and initial, like "Mary O.". If they don't have a place, they only see how many are going.

**Q18.** Is there a limit to how big a waiting list can be, or can it grow without limit?

**A.** I haven't thought about that. Your call.

**Q19.** Can a member who dropped out sign up again for the same trip, and if so do they go to the back of the queue?

**A.** Yes, they can sign up again, and they go to the back.

**Q20.** If a member signs up for a trip they're already going on or waiting for, should that be refused with an error or just return their current status?

**A.** Just return their current status with a 200, the same place or waiting position as before. They click twice, and an error makes them phone.

**Q21.** Can an organiser make another member an organiser, or remove organiser rights (including the first organiser from ORGANISER_EMAIL)?

**A.** I haven't thought about that. Your call.

**Q22.** Must member email addresses be unique, and should matching be case-insensitive (Bob@x.com = bob@x.com)?

**A.** Yes. Every member has their own address, compared ignoring case and spaces, so a second member with the same address is refused.

**Q23.** Should organisers be able to edit a member's name, phone or email, and should members be able to edit their own details?

**A.** I haven't thought about that. Your call.

**Q24.** Can an organiser add or remove a specific member to/from a trip on their behalf (e.g. someone phones in)?

**A.** Yes. The organiser's sign-up or drop-out carries the `member_id`, and the member is emailed. Some members phone.

**Q25.** Can trips be created or moved to a start time in the past, and can a trip with 0 places exist?

**A.** I haven't thought about that. Your call.

**Q26.** Should a reminder be sent if someone signs up after the reminder time has already passed (e.g. signs up the night before)?

**A.** Yes. Send it to them at once, one time.

**Q27.** Is there anything a trip needs beyond title, start time and places that the screens will want — e.g. meeting point, description, end time, leader?

**A.** I haven't thought about that. Your call.

**Q28.** Should the people on the waiting list be emailed when their position changes, or only when they get a place?

**A.** I haven't thought about that. Your call.

**Q29.** Should a member be able to see a list of the trips they're going on or waiting for?

**A.** I haven't thought about that. Your call.

**Q30.** Is it acceptable that phone numbers are shown only to organisers, never to other members?

**A.** Yes, phone numbers and full names are for organisers only. The committee doesn't want phone numbers getting around.

**Q31.** Q17 lists 'offered' as a possible state, but Q1 says people are moved off the waiting list automatically. Is there ever an 'offered' state, and if so, when does it happen and how long does an offer last?

**A.** Yes. In the last 24 hours before a trip a freed place isn't given automatically, because someone moved up an hour before may never see it. Everyone waiting is emailed, and the first to accept with `POST /trips/{id}/accept` gets it. The offer stays open until the trip starts.

**Q32.** Which time zone is 'club time' for the 09:00 reminder (e.g. Europe/London, with summer time), and does 'two days before' mean 09:00 on the calendar day two days before the trip date?

**A.** It's whatever `timezone` is set in the config, as an IANA name, and `Europe/London` with its summer time if nothing is set. Everyone's in one place, so 9:00 must mean 9:00. Whether 'two days before' counts calendar days or exactly 48 hours I haven't thought about. Your call.

**Q33.** Where should the config with reminder_days, reminder_hour and club_contact live: a file such as DATA_DIR/config.json, environment variables, or something else? What defaults should apply if it is missing?

**A.** In `DATA_DIR/config.json`, read at start, with every key optional. If it's missing, `reminder_days` is 2 and `reminder_hour` is 9, and `club_contact` is just an address the club fills in. The numbers will be argued about at the next committee meeting, so they shouldn't be in the code.

**Q34.** How are a trip's contacts changed: through a `contacts` list of member ids in PATCH /trips/{id}, or another way? Must contacts be organisers?

**A.** Through `contacts`, a list of organiser member ids, set with `PATCH /trips/{id}`. Yes, they're chosen from the organisers.

**Q35.** Which events should email a trip's contacts? For example, any drop-out, a drop-out within the reminder window, a place freed with nobody waiting, or the trip becoming full.

**A.** I haven't thought about which events should trigger one. Your call.

**Q36.** When an organiser signs someone up on their behalf and the trip is full, should that person join the waiting list like anyone else, or may the organiser put them straight into a place over the limit?

**A.** I haven't thought about that. Your call.

**Q37.** May organisers sign members up or drop them out after the trip has started, for example to fix the record afterwards, or does the start-time cut-off apply to organisers too?

**A.** I haven't thought about that. Your call.

**Q38.** If an organiser adds a member whose address belongs to a switched-off member, should that member be switched back on with their history, or should the request be refused?

**A.** I haven't thought about that. Your call.

**Q39.** When a member is switched off, should their place on a trip that has already started stay as it is, and should the trip's contacts be told that places were freed?

**A.** I haven't thought about that. Your call.

**Q40.** Can a cancelled trip be un-cancelled or edited, or is cancellation final?

**A.** I haven't thought about that. Your call.

**Q41.** Should the person who is signed up or dropped out by an organiser on their behalf get the same email they would get if they had done it themselves, or a different one that says the organiser did it?

**A.** They must be emailed either way. Whether the email says the organiser did it I haven't thought about. Your call.
