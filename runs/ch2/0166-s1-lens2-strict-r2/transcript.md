# Questions put to the client, and the client's answers

**Q1.** When someone drops out of a full trip and people are waiting, should the first person on the waiting list automatically get the place (and an email), or should an organiser approve it?

**A.** Automatically. The first person waiting gets the place and an email; it's fair and it's no work for the organiser.

**Q2.** Should login emails be sent only to addresses of existing members, and should POST /login/request answer identically (200, no hint) for unknown addresses so membership can't be probed?

**A.** Yes, only people an organiser has added as members get a link; an unknown address creates nothing and gets no mail. And yes, the reply is the same for a member and a stranger, same status and body, otherwise anyone can find out who's in the club.

**Q3.** Is it right that only organisers may see other members' names and phones (members see only counts for trips, never the going/waiting lists)?

**A.** Not quite. A member who has a place sees the others going as first name and initial, like "Mary O.", in a `going` list of `{"name": ...}`. A member without a place sees only how many are going. Full names and phone numbers are for organisers only.

**Q4.** How long should a login link stay valid, and should it be single-use? (Proposals: 15–30 minutes, single-use.)

**A.** Seven days, and it can be used more than once. Members open mail days late and click twice, and nothing here is worth stealing.

**Q5.** How long should a session last before the member has to log in again? (Proposal: 30 days, with logout/removal invalidating it.)

**A.** Ninety days. They shouldn't have to keep logging in. A member who's been removed from the club can't log in, though.

**Q6.** When a member is deleted, should they be removed from all upcoming trips (promoting waiting people), should their sessions and login links stop working immediately, and should they be emailed?

**A.** We don't delete them, we switch them off. They can't log in any more, their places on future trips are freed and passed on to whoever's waiting by the normal rules, and they get no mail.

**Q7.** When an organiser deletes a member, should their personal data be erased or kept in trip history?

**A.** Kept. They're switched off, not deleted, and past trips still show them, because the club wants its trip history.

**Q8.** Can organisers create other organisers (organiser: true on POST /members) and demote them? May an organiser delete themselves or the last remaining organiser (suggest blocking removal of the last one)?

**A.** I haven't thought about that. Your call.

**Q9.** When a trip is cancelled, should everyone going or waiting get an email, and should the trip still show in the trip list (marked cancelled) or disappear?

**A.** Everyone going or waiting gets an email, and the trip stays in the list marked `"cancelled": true`. A trip that vanishes makes people phone.

**Q10.** When should the reminder be sent: how long before the trip starts (e.g. 24 or 48 hours)? Should it go to going members only, or waiting people too?

**A.** One reminder, two days before, at 09:00 club time, and only to people with a place. Those are `reminder_days` and `reminder_hour` in the config, because the committee will argue about them. Two days leaves time to fill a freed place before the last 24 hours.

**Q11.** If a trip's start time is changed by an organiser, should going and waiting people be emailed, and should the reminder be rescheduled to the new time?

**A.** I haven't thought about that. Your call.

**Q12.** When an organiser raises the number of places on a trip, should waiting people be promoted automatically in order?

**A.** Yes. They move up by the normal rules, in order, and each one gets an email.

**Q13.** When an organiser lowers places below the number already going, should existing people keep their places, or should the last to sign up be moved to the waiting list?

**A.** Nobody is removed. The trip is just over-full and takes no more sign-ups, and the organiser sorts it out. The tool doesn't throw anyone off a trip by itself.

**Q14.** If a member drops out very close to the trip start (say within 24 hours), should that be allowed normally, blocked, or flagged to organisers?

**A.** Allowed as normal. In the last 24 hours the freed place isn't handed to the next person, though. Everyone waiting is emailed and the first to accept with `POST /trips/{id}/accept` gets it. Someone moved up an hour before might never see it, and the seat would go empty.

**Q15.** Can members sign up for trips that have already started or been cancelled? (Assumed no, with past trips remaining visible to organisers.)

**A.** Nobody can sign up once a trip has started. On cancelled trips I haven't thought about it; your call. Past trips are left out of the list unless someone asks for them.

**Q16.** Should the same person signing up twice be an error or just return their current status without changing anything?

**A.** Not an error. It returns 200 with their current state, the same as the first time, and takes no second place. They click twice, and an error makes them phone.

**Q17.** If a member promoted from the waiting list drops out again, or re-signs up after dropping out, should they go to the back of the queue?

**A.** Yes, if they drop out and sign up again, they go to the back.

**Q18.** Should organisers be able to add or remove a member on a trip on behalf of that member, or only members manage their own sign-ups?

**A.** Organisers can sign a member up or drop them out on their behalf, with `member_id` in the body, and the member is emailed. Some members phone. A member can't do it for someone else.

**Q19.** Should members be able to view or edit their own details (name, phone, email), or is that organiser-only?

**A.** I haven't thought about that. Your call.

**Q20.** Should emails about changes (promotion from waiting list, trip cancelled, trip changed) ever include names/phones of other members? (Suggest never.)

**A.** I haven't thought about that. Your call.

**Q21.** Should the waiting list position be shown to the member in emails and in the trip view for their own status (e.g. a 'my_status' field on the trip)?

**A.** Yes. A member reading a trip sees their own state in `me`, with `status` as going, waiting, offered or none, and `position` when they're waiting. They aren't shown how long the list is or who is on it.

**Q22.** Should I rate-limit login requests per email and per client (e.g. 5 per hour) to prevent email flooding and token guessing?

**A.** At most three login links per email address per hour, and that counts addresses that aren't members too. Past that no mail is sent, but the reply looks the same. It stops someone filling a member's inbox.

**Q23.** Is there a maximum number of places or trips a member can sign up for at once, or any rule such as no overlapping trips?

**A.** A member holds one place on a trip for themselves. Beyond that I haven't thought about it. Your call.

**Q24.** Are there any data-retention expectations, e.g. deleting past trips' attendee data after some period?

**A.** I haven't thought about that. Your call.

**Q25.** For the last-24-hours release, how should `POST /trips/{id}/accept` work for the member: what `status` do they see in `me` (the "offered" state), does a waiting person stay on the waiting list until they accept, and what should accept return if someone else already took the place?

**A.** While the offer is out their `me` status is "offered". Whether they keep their waiting position until they accept, I haven't thought about; your call. The first to accept gets 200 `{"status": "going"}`. Anyone who accepts after the place has gone is told plainly that it has gone, and a repeat accept by the winner still succeeds.

**Q26.** When an organiser raises places or a place frees up earlier than 24 hours before the trip, and the trip is already inside the last 24 hours, does the same offer-to-everyone-waiting rule apply, and does an offer ever expire before the trip starts?

**A.** Yes. Inside the last 24 hours any free place goes to everyone waiting and the first to accept gets it, however the place came free. The offer doesn't expire; it stays open until the trip starts. If the place is still empty a set number of hours before the start, the organisers are emailed; that's `empty_place_alert_hours` in the config, 6 unless changed.

**Q27.** When a switched-off member's places are freed, and the trip is within the last 24 hours, should the same 'everyone waiting is emailed, first to accept gets it' rule apply? If you have no view, yes.

**A.** Yes. Their freed places are passed on by the normal rules, so inside the last 24 hours it's everyone waiting emailed and first to accept.

**Q28.** Should an organiser who signs a member up on their behalf be able to override a full trip (add to going beyond places), or does the member simply join the waiting list as usual? If you have no view, same rules as the member, including waiting list.

**A.** I haven't thought about that. Your call.

**Q29.** Should signing up for a cancelled trip be refused? If you have no view, I'll refuse it with a 4xx error, and also refuse dropout/accept on cancelled trips.

**A.** I haven't thought about that. Your call.

**Q30.** Should trip times and the 09:00 reminder hour be in a fixed club timezone (which one, e.g. Europe/London), and what should happen if a trip is created or moved so that the reminder time is already past: send none, or send immediately?

**A.** Every time is in the club's own time zone, set once as `timezone` in `DATA_DIR/config.json`, `Europe/London` if it's not set. Everyone's in one place, so "9:00" has to mean 9:00. On a trip created or moved after its reminder time has passed, I haven't thought about it; your call.

**Q31.** Should the reminder and change emails respect only current state, e.g. someone who drops out before 09:00 two days before gets no reminder, and a trip that begins less than two days away gets no reminder at all? If you have no view, I'll do exactly that.

**A.** Yes, the reminder goes only to people who have a place when it's sent, so someone who dropped out gets none. On a trip set up less than two days ahead, I haven't thought about it; your call.

**Q32.** When an organiser changes a trip's start time, should going people (and waiting people) be emailed, and should the reminder follow the new time (and be sent again if it was already sent)? If you have no view, I'll email everyone going or waiting and move the reminder.

**A.** I haven't thought about that. Your call.

**Q33.** Can organisers create other organisers and demote them, and may the last remaining organiser be switched off? If you have no view, I'll allow organiser:true on POST /members, and block switching off the last active organiser.

**A.** I haven't thought about that. Your call.

**Q34.** If an organiser adds a member whose email belongs to a switched-off member, should that reactivate the old record (keeping history) or be refused as a duplicate? If you have no view, I'll reactivate and update their details.

**A.** Every member has their own address, compared ignoring case and spaces, so a second member with the same address is refused. Whether to bring the switched-off record back instead, I haven't thought about; your call.

**Q35.** Should the trip list show cancelled trips that are still in the future, and how does an organiser ask for past trips (e.g. ?include_past=true)? Do members get that option too?

**A.** Yes, a cancelled trip stays in the list marked `"cancelled": true`, because a trip that vanishes makes people phone. How past trips are asked for is up to you. Whether members get that option too, I haven't thought about; your call.

**Q36.** Should the `going` list that a member with a place sees include themselves, and should it be sorted by sign-up order? If you have no view, I'll include them, in sign-up order, and show non-going members only a `going_count`.

**A.** I haven't thought about that. Your call.

**Q37.** Should emails to members ever include other members' names or phones? If you have no view, I'll never include them, only trip title, time, and the recipient's own status/position.

**A.** I haven't thought about that. Your call.

**Q38.** Should a member be able to see and update their own name and phone (not email or organiser status)? If you have no view, I'll add GET /me and PATCH /me for name and phone only.

**A.** I haven't thought about that. Your call.

**Q39.** Should past trips' attendee data (names/phones in organiser view) be kept indefinitely? If you have no view, I'll keep everything indefinitely, as you want trip history.

**A.** I haven't thought about that. Your call.
