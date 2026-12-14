# Questions put to the client, and the client's answers

**Q1.** When a place frees up on a full trip, should the first person waiting get it automatically (and be emailed), or be offered it and have to accept within a time limit?

**A.** Automatically. The first person waiting gets the place and is emailed. It's fair and it's no work for the organiser.

**Q2.** If places are offered or filled automatically, should that still happen close to the trip start, and is there a cut-off (e.g. 24 hours before) after which nobody is moved up?

**A.** In the last 24 hours nobody is moved up automatically, because someone moved up an hour before may never see it and the seat goes empty. Instead everyone waiting is emailed and the first to accept gets it, with `POST /trips/{id}/accept`. Keep the 24 as `late_window_hours` in the config.

**Q3.** Can members drop out at any time before the trip, or is there a deadline after which they can't (or need to contact an organiser)?

**A.** Any time before the trip starts. There's no earlier deadline, and a late drop-out is exactly what the last-24-hours rule is there for.

**Q4.** Should signups close at some point before the trip starts, and if so, how long before?

**A.** No, sign-ups stay open until the trip starts. Once it has started nobody can sign up.

**Q5.** How long before the trip should the reminder be sent?

**A.** Two days before, at 09:00 club time. That leaves time to fill a freed place before the last-24-hours rule starts. Put them in the config as `reminder_days` and `reminder_hour`.

**Q6.** Should people on the waiting list also get a reminder, or only those with a place?

**A.** Only those with a place. The reminder is for people who are going.

**Q7.** If someone gets a place after the reminder time has passed, should they get a reminder straight away?

**A.** Yes, send it to them at once, one time only.

**Q8.** If an organiser changes a trip's start time, should the reminder be sent again for the new time, even if one already went out?

**A.** I haven't thought about that. Your call.

**Q9.** If an organiser reduces the number of places below the number already going, what should happen: refuse the change, bump the latest sign-ups to the front of the waiting list, or let the trip stay over-full?

**A.** Let it stay over-full. Nobody is removed, the trip takes no more sign-ups, and the organiser sorts it out. The tool doesn't throw anyone off a trip by itself.

**Q10.** If an organiser increases places, should waiting people be moved up automatically in order?

**A.** Yes. They move up by the normal rules, in order, and each one is emailed.

**Q11.** Which trip changes should email people (title, start time, places, cancellation), and should those on the waiting list be told too?

**A.** Cancellation, definitely. Everyone signed up or waiting gets an email, and the trip stays in the list marked `cancelled: true` so nobody has to phone to find out. The other changes I haven't thought about. Your call.

**Q12.** Should members get a confirmation email for their own actions (signing up, joining the waiting list, dropping out), or only when something changes without them doing it?

**A.** I haven't thought about that. Your call.

**Q13.** Should organisers be emailed about anything, such as a dropout close to the trip or a place left unfilled?

**A.** A dropout close to the trip I haven't thought about. A place left unfilled, yes: if a place is still empty a set number of hours before the start, email the trip's contacts. Make that `empty_place_alert_hours`, 6 unless changed.

**Q14.** Can organisers add or remove a particular member on a trip themselves (for example, when someone phones in), even if it's full?

**A.** Yes. An organiser can sign a member up or drop them out for them, by sending `member_id`, and the member gets an email. Some members phone. What happens when the trip is full I haven't thought about. Your call.

**Q15.** If someone drops out and then signs up again, do they go to the back of the queue?

**A.** Yes, they go to the back.

**Q16.** Can a member be signed up for two trips that overlap or fall on the same day?

**A.** I haven't thought about that. Your call.

**Q17.** Is there any limit on how many upcoming trips one member can be on at once?

**A.** I haven't thought about that. Your call.

**Q18.** Can members bring guests, or is it strictly one place per member?

**A.** One guest per trip. The guest is named and takes a place; call the field `guest_name`. Partners come along, and more than one would crowd members out.

**Q19.** When a member is removed from the club, should they be dropped from upcoming trips (with waiting people moved up) and logged out immediately?

**A.** Yes. They're switched off so they can't log in. Their places on future trips are freed and passed on to people waiting in the usual way.

**Q20.** Should a removed member's name and phone be erased from past trip records, or kept for history?

**A.** Kept. They're switched off, not deleted, because the club wants its trip history, so past trips still show them.

**Q21.** Should a removed member be able to be added again later with the same email?

**A.** I haven't thought about that. Your call.

**Q22.** Should ordinary members see who else is going on a trip (names only, say), or just the number of places taken?

**A.** A member who has a place sees the others going as first name and initial, like "Mary O.", in a `going` list. A member without a place sees only how many are going. Full names and phone numbers are for organisers only, because phone numbers must not get around.

**Q23.** Should the trip list include past and cancelled trips, or only upcoming ones?

**A.** Past trips are left out unless someone asks for them. Cancelled trips stay in, marked as cancelled.

**Q24.** Can an organiser also sign up for trips as an ordinary participant?

**A.** I haven't thought about that. Your call.

**Q25.** How long should an emailed login link stay valid, and should it work only once?

**A.** Seven days, and it can be used more than once. Members open their mail days late and click twice, and nothing here is worth stealing.

**Q26.** How long should a member stay logged in before needing a new link?

**A.** Ninety days.

**Q27.** Do you need a way to import your existing 200 members in bulk, or will organisers add them one at a time?

**A.** I haven't thought about that. Your call.

**Q28.** Do trips need any other details, such as a description, meeting point, difficulty or cost?

**A.** I haven't thought about that. Your call.

**Q29.** Are email times shown to members in UK time, or another time zone?

**A.** The club's own time zone, set once in the config as `timezone`, Europe/London if it isn't set. Write times as 24-hour HH:MM. Everyone is in one place, and 9:00 has to mean 9:00.

**Q30.** You mentioned emailing "the trip's contacts" about empty places: who are they (chosen by the organiser for each trip, whoever created it, or all organisers), and can there be more than one?

**A.** Each trip has its own list of contacts chosen from the organisers, and yes, there can be several. It starts as the organiser who made the trip, and you change it with `contacts` on `PATCH /trips/{id}`. If nobody is left on it, mail goes to the `club_contact` address in the config.

**Q31.** If a member with a guest signs up when only one place is left, should both wait together, or can the member take the place and the guest wait?

**A.** They wait together. A member and their guest are one booking, and the guest never holds a place or waits on their own.

**Q32.** If a member and guest are first on the waiting list and only one place frees up, should it go to the next person who fits, or be held until there are two?

**A.** It goes to the next person behind them who needs only one place, and the pair stays first in line. An empty seat is worse than a skipped turn.

**Q33.** Can a member add, change or remove their guest after signing up, and if adding one when the trip is full, what should happen to the member's own place?

**A.** Adding a guest later is just a second `POST /trips/{id}/signup` with `guest_name`. If the trip is full it's refused with a plain message and their own booking stays exactly as it was, because a guest never waits alone. Changing or removing a guest I haven't thought about. Your call.

**Q34.** In the last 24 hours, if a place is free while others are still waiting, can someone not on the list sign up and take it straight away, or must they join the list and be emailed like everyone else?

**A.** I haven't thought about that. Your call.

**Q35.** Should the empty-place email still go to the contacts if people are on the waiting list but none has accepted, and is once per trip enough?

**A.** Yes, it still goes even if people are waiting, because the offer can sit there unanswered and the seat would go empty. Once per trip is enough.

**Q36.** In the guest rules, should members with a place see guests in the `going` list (as first name and initial), and do organisers need a phone number for each guest?

**A.** I haven't thought about either of those. Your call.

**Q37.** If a waiting member adds a guest (by signing up again with `guest_name`), should the pair keep the member's place in the queue or go to the back?

**A.** I haven't thought about that. Your call.

**Q38.** If a member who already has a place adds a guest when one place is free but others are waiting (for example in the last 24 hours, before anyone has accepted), should the guest get that place or should the request be refused?

**A.** I haven't thought about that. Your call.

**Q39.** In the last 24 hours, if only one place is free, should a waiting member with a guest still be emailed, and if so may they take it by leaving the guest behind?

**A.** Yes, in the last 24 hours everyone waiting is emailed and the first to accept with `POST /trips/{id}/accept` gets it, so that seat doesn't go empty. Whether a pair can take it by leaving the guest behind in that window I haven't thought about. Your call.

**Q40.** If the empty-place check time (6 hours before) passes with the trip full and someone drops out after that, should the contacts be emailed then?

**A.** I haven't thought about that. Your call.

**Q41.** If someone has already had their reminder, then drops out and later gets a place on the same trip again, should they get a second reminder?

**A.** I haven't thought about that. Your call.

**Q42.** After a trip has started, may an organiser still add or drop members on it (say, to correct who actually went), or is the list then frozen?

**A.** I haven't thought about that. Your call.
