# Questions put to the client, and the client's answers

**Q1.** When a place becomes available, should the first person on the waiting list get it automatically, or be offered it and have to accept within a time limit (and if so, how long before it passes to the next person)?

**A.** Automatically. The first person waiting gets the place and is emailed. It's fair, and it's no work for the organiser.

**Q2.** Can anyone request a login link and become a member, or must an organiser have added them first?

**A.** An organiser has to add them first. Nobody registers themselves, because the club knows its members and open sign-up invites strangers on to trips.

**Q3.** Is there a deadline before a trip after which members can no longer sign up, join the waiting list or drop out, or after which waiting-list promotions stop? If so, how long before?

**A.** Nobody can sign up once the trip has started. Promotions change in the last 24 hours, set by `late_window_hours` in the config. A freed place isn't given automatically then. Everyone waiting is emailed and the first to accept gets it with `POST /trips/{id}/accept`, because someone moved up an hour before may never see the email.

**Q4.** Are there any rules about who gets priority or who may join a trip, such as guests, unpaid memberships or people who often drop out late?

**A.** A member may bring one named guest per trip, sent as `guest_name`, and the guest takes a place. Partners come along, but more than one guest crowds members out. Otherwise it's first come, first served. Ask me about specifics.

**Q5.** If an organiser reduces a trip's places below the number already going, should the change be refused, or should some people (for example the most recent sign-ups) be moved to the front of the waiting list?

**A.** Neither. Nobody is removed. The trip is just over-full and takes no more sign-ups until the organiser sorts it out. The tool doesn't throw anyone off a trip by itself.

**Q6.** When an organiser increases the number of places, should waiting members be moved in automatically in list order?

**A.** Yes. They move up by the normal rules and get an email.

**Q7.** Can organisers add or remove a particular member from a trip themselves, or reorder the waiting list?

**A.** Yes, an organiser can sign a member up or drop them out on their behalf by passing `member_id`, and the member is emailed. Some members phone rather than use it. As for reordering the waiting list, I haven't thought about that. Your call.

**Q8.** Which changes should email the affected members: sign-up, joining the waiting list, drop-out, promotion, a change of trip time or title, cancellation (including to those waiting), or anything else?

**A.** Anyone who's moved up off the waiting list gets an email. A cancellation goes to everyone signed up or waiting, because a trip that just vanishes makes people phone. Ask me about specifics.

**Q9.** Should members be able to see who else is going on a trip, or should names and phone numbers be visible to organisers only?

**A.** A member who has a place sees the others going as first name and initial, like "Mary O.". Phone numbers and full names are for organisers only. A member without a place sees only how many are going, because phone numbers mustn't get around.

**Q10.** Can a member be booked on two trips that overlap or fall on the same day, and is there any limit on how many trips one person can hold at once?

**A.** I haven't thought about that. Your call.

**Q11.** Should members be able to sign up as soon as a trip is created, or is there a date when sign-ups open?

**A.** I haven't thought about that. Your call.

**Q12.** Do trips need other details such as meeting point, description, finish time or cost?

**A.** I haven't thought about that. Your call.

**Q13.** Should members be able to see their own status (going, or waiting and at what position) when they list or view trips?

**A.** Yes. A member sees their own state, going, waiting with their position, offered, or none, in a `me` field on the trip. They aren't shown how long the waiting list is or who's on it.

**Q14.** How long before a trip should the reminder email be sent?

**A.** Two days before, at 09:00 club time. That leaves time to fill a freed place before the 24-hour rule starts. Put both in the config as `reminder_days` and `reminder_hour`.

**Q15.** Should reminders go only to people with places, or also to people on the waiting list?

**A.** Only people with a place. The reminder should also say how to drop out.

**Q16.** Should organisers get any emails, for example about sign-ups, drop-outs (especially close to the trip) or places that stay unfilled?

**A.** If a place is still empty a set number of hours before the start, the trip's contacts get an email. Make that `empty_place_alert_hours`, 6 unless changed. I haven't thought about sign-ups or drop-outs. Your call.

**Q17.** When an organiser removes a member, should their bookings and waiting-list entries be removed from future trips immediately, with waiting members promoted, and should their personal details be erased or kept in past trip records?

**A.** They're switched off, not deleted. Their places on future trips are freed and passed on by the normal rules, and past trips still show them, because the club wants its history. The removed member gets no mail.

**Q18.** Can organisers make other members organisers or remove that role later, and should the club always be left with at least one organiser?

**A.** I haven't thought about that. Your call.

**Q19.** May organisers also sign up for trips as ordinary members?

**A.** I haven't thought about that. Your call.

**Q20.** If someone signs up or is promoted after the reminder time has passed but before the trip, should they get a reminder straight away?

**A.** Yes, send it to them straight away, once.

**Q21.** If a trip's start time changes after its reminder was sent, should another reminder be sent at the new reminder time?

**A.** I haven't thought about that. Your call.

**Q22.** Should the trip list include past and cancelled trips, or only upcoming ones?

**A.** Trips are listed soonest first, with past trips left out unless asked for. Cancelled trips stay in the list marked `"cancelled": true`, because a trip that vanishes makes people phone.

**Q23.** Do you have an existing member list to load, or is adding members one at a time through the service enough?

**A.** I haven't thought about that. Your call.

**Q24.** Should members be able to update their own name, phone or email, or is that for organisers only?

**A.** I haven't thought about that. Your call.

**Q25.** What time zone and date format should emails use when showing trip times?

**A.** The club's own time zone, set once as `timezone` in the config, with times written as 24-hour HH:MM. Everyone is in one place, so "9:00" must mean 9:00.

**Q26.** How long should an emailed login link remain valid?

**A.** Seven days. Members open their mail days late.

**Q27.** Should a login link work only once?

**A.** No, it can be used more than once. They click twice, and nothing here is worth stealing.

**Q28.** How long should a member stay logged in before needing a new link?

**A.** Ninety days.

**Q29.** Should requesting a new login link invalidate any earlier unused links for that member?

**A.** I haven't thought about that. Your call.

**Q30.** If the service was stopped when a reminder became due, should it send the missed reminder on restart if the trip has not yet started?

**A.** Yes. Each reminder is sent exactly once, restart or not.

**Q31.** Should waiting members receive an email whenever their position in the queue changes?

**A.** I haven't thought about that. Your call.

**Q32.** If a removed member is added again with the same email address, should they start fresh or recover their previous bookings?

**A.** I haven't thought about that. Your call.

**Q33.** If a member with a guest needs two places but only one is free at sign-up, should both wait together, should the member take the place alone, or something else?

**A.** I haven't thought about that. Your call.

**Q34.** If the first waiting booking needs two places and only one is free, should they keep their turn until two are free, be passed over for the next person who fits, or be split?

**A.** They keep their turn and stay first in line until two places are free. Someone behind them who needs one place gets the single place ahead of them, because an empty seat is worse than a skipped turn.

**Q35.** In the last 24 hours, if people are waiting and a place is free, is it reserved for them to accept, or can a member who isn't on the waiting list claim it through normal sign-up?

**A.** I haven't thought about that. Your call.

**Q36.** How long should a late-place offer remain valid if nobody accepts it?

**A.** It stays open until the trip starts. Better a late taker than an empty seat.

**Q37.** When someone accepts the last available place, should the other members who were offered it return to the waiting list and be eligible for another offer if a place opens again?

**A.** Everyone else who was offered it gets an email straight away saying the place has gone. They never stopped waiting, so they're still on the list as before.

**Q38.** May a member add, remove or rename their guest after signing up (including while waiting), through which call, and should adding a guest affect the member's existing place or queue priority?

**A.** I haven't thought about that. Your call.

**Q39.** When an organiser signs a member up for a full trip, does the member join the waiting list as usual, or can the organiser put them on over the limit?

**A.** They join the waiting list as usual and are told their position. It's a sign-up on their behalf, nothing more.

**Q40.** How should organisers specify a trip's contacts (including the field name when creating or editing a trip), and who should receive the empty-place alert if none are set?

**A.** Each trip has `contacts`, a list of organiser member ids set with `PATCH /trips/{id}`. It starts as the organiser who made the trip, and any organiser can change it. If none are left, mail goes to the club contact in the config, `club_contact`.

**Q41.** Should the empty-place alert be sent only once per trip, or again if the trip fills and another place then opens before departure?

**A.** I haven't thought about that. Your call.

**Q42.** After a trip has started, should members still be able to drop out, or is the record of who was going frozen at departure?

**A.** Too late. A drop-out after the start is refused with a plain message saying the trip has started, and they still show as going. Money and reservations are the organiser's business, not the tool's.

**Q43.** What is the club's time zone (e.g. Europe/London), and which should the service use if none is configured?

**A.** It's the `timezone` setting in the config, an IANA name, and `Europe/London` if it isn't set. Everyone is in one place, so "9:00" must mean 9:00.

**Q44.** Who should see a guest's name: only organisers, or also other members with a place (and if so, in what form)?

**A.** Organisers see it as `guest_name` on the entry in their going and waiting lists. Whether other members see it, I haven't thought about that. Your call.

**Q45.** Should a change to a trip's title or start time email everyone going and waiting, only people with places, or nobody?

**A.** I haven't thought about that. Your call.

**Q46.** Should members get confirmation emails for their own sign-ups, waiting-list entries and drop-outs, as they do when an organiser acts on their behalf?

**A.** I haven't thought about that. Your call.

**Q47.** How should the settings (timezone, late_window_hours, reminder_days, reminder_hour, empty_place_alert_hours) be supplied: a JSON file (e.g. DATA_DIR/config.json), an organiser-only API, or another way?

**A.** A JSON file, `DATA_DIR/config.json`, read when the server starts, with every key optional. The numbers will be argued about at the next committee meeting, so they shouldn't be in the code.
