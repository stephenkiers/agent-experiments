# Questions put to the client, and the client's answers

**Q1.** When a place frees up on a full trip, should the first person waiting get it automatically (and be emailed), or be offered it and have to accept within a time limit?

**A.** Automatically. The first person waiting gets the place and is emailed. It's fair and it's no work for the organiser.

**Q2.** Do any members share an email address (a couple, say) or have none at all, and if so how should they log in, sign up and get emails?

**A.** Every member has their own address, so a second member with the same address is refused. Addresses are compared ignoring case and spaces. Members with no email at all I haven't thought about. Your call.

**Q3.** Is it strictly first come, first served, or should some people get priority for places, such as those who missed out last time or newer members?

**A.** Strictly first come, first served. It has to be fair and plain to see.

**Q4.** Do sign-ups open as soon as a trip is created, or should organisers be able to prepare it first and open sign-ups at a set date and time so everyone has a fair chance?

**A.** I haven't thought about that. Your call.

**Q5.** If places are handed out automatically, should that still happen close to the trip (say the day before or on the morning), or is there a cut-off after which the waiting list is frozen or people are only asked?

**A.** In the last 24 hours it isn't given automatically. Everyone waiting is emailed and the first to accept gets it, with `POST /trips/{id}/accept`. Someone moved up an hour before may never see the email, and the seat goes empty.

**Q6.** Is there a deadline after which members can no longer drop out themselves, and if so how long before the start, and should the organiser be told about late dropouts?

**A.** I haven't thought about that. Your call.

**Q7.** Does a trip leader or organiser who is going take up one of the limited places, are they guaranteed a place, and do they sign up the same way as everyone else?

**A.** I haven't thought about that. Your call.

**Q8.** Can guests, visitors or prospective members come on trips, or is every place for a named member? If they can, how should they get a place?

**A.** A member may bring one named guest per trip, and the guest takes a place. Partners come along, but more than one would crowd members out. Call the field `guest_name` on the sign-up.

**Q9.** Is there anyone who should be blocked from signing up without being removed, such as members with lapsed subscriptions or repeated no-shows, and how would the system know?

**A.** I haven't thought about that. Your call.

**Q10.** Do any trips need payment or a deposit, and if so should the service record who has paid, and does payment affect who holds a place or what happens when someone drops out?

**A.** No. Money is the trip organiser's business, not the tool's.

**Q11.** If someone drops out and later signs up again while the trip is full, do they simply join the back of the waiting list?

**A.** Yes, they go to the back.

**Q12.** When an organiser raises the number of places on a trip with a waiting list, should waiting people be moved up in queue order, under the same rules as when someone drops out?

**A.** Yes. They move up by the normal rules and get an email.

**Q13.** If an organiser reduces the number of places below the number already going, what should happen: refuse the change, move the latest sign-ups to the front of the waiting list, or let the trip stay over-full?

**A.** Let it stay over-full and remove nobody. It takes no more sign-ups, and the organiser sorts it out. The tool doesn't throw anyone off a trip by itself.

**Q14.** Can organisers add or remove a particular member from a trip on their behalf (e.g. someone who phones in), and should an organiser be able to jump someone up the waiting list?

**A.** Yes, an organiser can sign a member up or drop them out on their behalf, and the member is emailed. Some members phone. The body carries `member_id`. Jumping someone up the waiting list I haven't thought about. Your call.

**Q15.** Should sign-ups close at some point before the trip starts, or stay open right up to the start time?

**A.** They stay open right up to the start. Nobody can sign up once it has started.

**Q16.** Which changes to a trip should email people (date/time, title, places, cancellation), and should people on the waiting list get those emails too?

**A.** A cancellation emails everyone signed up or waiting, and the trip stays in the list marked `cancelled: true`. A trip that vanishes makes people phone. For the other changes, I haven't thought about it. Your call.

**Q17.** If an organiser moves a trip to a new date after reminders have gone out, should a fresh reminder be sent before the new date, and do people keep their places?

**A.** I haven't thought about that. Your call.

**Q18.** If a trip's date changes, should people be able to drop out without it counting as late, even if the usual drop-out deadline has passed?

**A.** I haven't thought about that. Your call.

**Q19.** When should the reminder go out before a trip (e.g. 24 or 48 hours before), and should people on the waiting list get anything then too?

**A.** One reminder, 2 days before at 09:00 club time, and only to people with a place. It says how to drop out. Two days leaves time to fill a freed place before the 24-hour rule starts. Those are `reminder_days` and `reminder_hour` in the config.

**Q20.** Should members be emailed when a new trip is posted or opens for sign-up, and if so all members or only those who have asked to hear?

**A.** I haven't thought about that. Your call.

**Q21.** Do organisers need to send their own message to everyone on a trip, such as a change of meeting point or a weather warning, and should it reach the waiting list too?

**A.** I haven't thought about that. Your call.

**Q22.** When a trip is changed or cancelled, should the organiser be able to include a short message or reason in the email?

**A.** I haven't thought about that. Your call.

**Q23.** Can a cancelled trip be reinstated, and if so should the people who were going and waiting get their places back?

**A.** I haven't thought about that. Your call.

**Q24.** Should organisers be sent the final list of who's coming, with phone numbers, before each trip, and if so which organisers and how long before?

**A.** I haven't thought about that. Your call.

**Q25.** Should organisers be emailed about any activity, such as sign-ups or dropouts, and if so which and to whom (all organisers or just whoever created the trip)?

**A.** I haven't thought about that. Your call.

**Q26.** Do trips need other details such as a meeting point, description, difficulty or cost, which should be shown and included in the reminder?

**A.** I haven't thought about that. Your call.

**Q27.** Are any trips longer than a day, so that they need an end date as well as a start?

**A.** I haven't thought about that. Your call.

**Q28.** Can organisers make other members organisers or take that role away later, and should the service stop the last organiser from being removed or demoted?

**A.** I haven't thought about that. Your call.

**Q29.** Can every organiser manage every trip and every member, or only the trips they created?

**A.** Any organiser can do anything on any trip. There are six of them and no spare time.

**Q30.** Who keeps names, email addresses and phone numbers up to date: organisers only, or can members change their own?

**A.** I haven't thought about that. Your call.

**Q31.** When an organiser removes someone from the club, should they be taken off all future trips (freeing places for the waiting list) and emailed about it?

**A.** Yes, their places on future trips are freed and passed on to whoever is waiting. They're switched off, not deleted, so past trips still show them. They don't get an email about it.

**Q32.** How will your existing members and any already-booked trips get into the system: added one at a time, or imported from a list, and in what form is it?

**A.** I haven't thought about that. Your call.

**Q33.** Do organisers need anything besides a phone number about people on a trip, such as an emergency contact or medical notes, and who should be allowed to see it?

**A.** I haven't thought about that. Your call.

**Q34.** Are any members or guests under 18, and if so are there rules about them signing up or who sees their details?

**A.** I haven't thought about that. Your call.

**Q35.** Can ordinary members see who else is going on a trip (names only, say), or should that be visible to organisers only?

**A.** A member who has a place sees the others going as first name and initial, like "Mary O.", in the `going` list. A member without a place sees only how many are going. Full names and phone numbers are for organisers only, because phone numbers must not get around.

**Q36.** Should organisers record who actually turned up, and do no-shows or late dropouts have any consequence for future bookings?

**A.** I haven't thought about that. Your call.

**Q37.** How long should you keep past trips and former members' personal details before deleting them, and should a removed member's name and phone number stay in past trip records?

**A.** A removed member stays on past trips, because they're switched off, not deleted. The club wants its trip history. How long to keep things I haven't thought about. Your call.

**Q38.** Do organisers need a history of who signed up, dropped out or was moved up, and when, for instance to settle disputes about places?

**A.** I haven't thought about that. Your call.

**Q39.** When someone asks for a login link with an address that isn't a member's, should we silently send nothing, tell them to contact an organiser, or let them register themselves?

**A.** Send nothing, and give exactly the same reply as for a member. Otherwise anyone could find out who's in the club.

**Q40.** Which time zone are your members in, so that times in emails read correctly?

**A.** Everyone is in one place, so every time uses the club's own zone, set once as `timezone` in `config.json`. "9:00" must mean 9:00.

**Q41.** If a member wants to bring a guest (at sign-up, or when next in the queue) but only one place is free, should the member take it while the guest waits, should both wait together, or should the sign-up be refused?

**A.** They wait together as one booking. A guest never waits alone and never holds a place without the member.

**Q42.** If the first people waiting are a member and guest who need two places and only one frees up, should it go to the next person who fits, should everyone behind them wait until two places are free, or should the member be offered it alone?

**A.** It goes to the next person behind them who only needs one place, and the pair stays first in line until two places are free. An empty seat is worse than a skipped turn.

**Q43.** In the last 24 hours, if a place is free and people are waiting, can someone who isn't on the waiting list sign up and take it straight away, or is it reserved for those already waiting?

**A.** I haven't thought about that. Your call.

**Q44.** Can a member who has already signed up (going or waiting) add, remove or change their guest up to the start time without losing their own place or queue position, and if they add one to a full trip, where does the guest wait?

**A.** If they add a guest when the trip is full, it's refused with a plain message and their booking stays as it was, because a guest never waits alone. Adding a guest later is just a second `POST /trips/{id}/signup` with `guest_name`. Removing or changing a guest I haven't thought about. Your call.

**Q45.** When an organiser signs a member up for a full trip, should that member join the back of the waiting list like anyone else, or can the organiser put them on over the limit?

**A.** Like anyone else, they join the back of the waiting list and are told their position.

**Q46.** In the last 24 hours, if someone on the waiting list doesn't want a free place, or nobody accepts it, should they stay on the list with no further emails until another place frees up, and does the unclaimed place stay held for them until the start?

**A.** The offer stays open until the trip starts. If the place is still empty a set number of hours before the start, the trip's organisers get an email. That's `empty_place_alert_hours` in the config, 6 unless changed.

**Q47.** Should members who have a place see other people's guests in the `going` list, or only organisers and the host, and how should a guest appear (for example "Sam P., guest of Mary O." or just "guest of Mary O.")?

**A.** I haven't thought about that. Your call.

**Q48.** When an organiser removes a member who has brought a guest on a future trip, should the guest's place be freed too?

**A.** Yes. The guest goes when the member goes, and both places are passed on to whoever is waiting.

**Q49.** If someone gets a place after the reminder has already gone out (or signs up less than 2 days before), should they get a reminder straight away, or none?

**A.** They get the reminder straight away, once.

**Q50.** Once a trip has started, should drop-outs, accepts and organiser changes to its list all be refused, so that it stays as a record of who was going?

**A.** A drop-out after the start is refused with a plain message saying the trip has started, and they still show as going. Nobody joins part-way either. Organiser changes to the list after the start I haven't thought about. Your call.

**Q51.** Where should `config.json` live (next to `server.py`/in the repository root, or in `DATA_DIR`), what values should `timezone` (a name such as `Europe/London`), `reminder_days` and `reminder_hour` have for your club, and what should be used if the file is missing?

**A.** It lives in `DATA_DIR/config.json`, and every key is optional. If something isn't set, `timezone` is `Europe/London`, `reminder_days` is 2 and `reminder_hour` is 9, so a missing file just means those defaults. The committee will argue about the numbers, which is why they're not in the code.

**Q52.** How long should an emailed login link work, can it be used more than once, and how long should a member stay logged in (or shall we choose, say 30 minutes, single use and 30 days)?

**A.** Not 30 minutes. A link works for 7 days and can be used more than once, and they stay logged in for 90 days. Members open mail days late and click twice, and nothing here is worth stealing.

**Q53.** If an organiser adds someone with the email address of a removed member, should that switch the old record back on, or be refused?

**A.** I haven't thought about that. Your call.

**Q54.** Should `GET /trips` show ordinary members past trips as well as upcoming ones?

**A.** No. Upcoming trips only, soonest first, and past trips only when they ask for them.
