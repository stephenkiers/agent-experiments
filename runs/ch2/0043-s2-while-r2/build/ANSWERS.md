# Questions put to the client, and the client's answers

**Q1.** When a place frees up on a full trip, should the first person waiting be given it automatically (and emailed), or be offered it and have to accept within a time limit (and if so, how long)?

**A.** Given to them automatically, and they're emailed. It's fair and it's no work for the organiser.

**Q2.** Close to the trip, should the waiting list stop moving people up automatically (for example in the last 24 hours)? If so, what should happen to a place that frees up then?

**A.** Yes, in the last 24 hours nobody is moved up automatically, because someone moved up an hour before may never see it and the seat goes empty. Everyone waiting is emailed and the first to accept gets it, with `POST /trips/{id}/accept`. The 24 is `late_window_hours` in the config.

**Q3.** Is there a deadline after which a member can no longer drop out, or can they drop out right up to the start time?

**A.** Right up to the start. Once the trip has started it's too late to drop out.

**Q4.** When do sign-ups close: at the trip's start time, some time before it, or at a date the organiser sets for each trip?

**A.** At the trip's start time. Nobody can sign up for a trip that has started.

**Q5.** If an organiser reduces the number of places below the number already going, should the change be refused, should the most recent sign-ups go back to the head of the waiting list, or should everyone keep their place with the trip over-full?

**A.** Everyone keeps their place and the trip is over-full. It takes no more sign-ups and the organiser sorts it out. The tool doesn't throw anyone off a trip by itself.

**Q6.** How long before the trip should the reminder be sent?

**A.** Two days before, at 09:00 club time. That leaves time to fill a freed place before the last 24 hours start. Put them in the config as `reminder_days` and `reminder_hour`.

**Q7.** If someone gets a place after the reminder time has already passed, should they get a reminder straight away?

**A.** Yes, send it to them straight away, once.

**Q8.** If a trip is moved to a new date after its reminder has gone out, should people get another reminder before the new date?

**A.** I haven't thought about that. Your call.

**Q9.** Should people on the waiting list get a reminder too, or only those with a place?

**A.** Only those with a place. The reminder tells them how to drop out, which means nothing to someone waiting.

**Q10.** Should members get a confirmation email for things they do themselves (signing up, joining the waiting list, dropping out), or only for things that happen to them?

**A.** I haven't thought about that. Your call.

**Q11.** Which edits to a trip should email the people signed up: date/time, title, number of places?

**A.** I haven't thought about that. Your call.

**Q12.** Should people on the waiting list also be told when a trip is changed or cancelled?

**A.** For a cancellation, yes. Everyone signed up or waiting is emailed, because a trip that vanishes makes people phone. For other changes I haven't thought about it. Your call.

**Q13.** Should organisers be emailed about anything, such as someone dropping out shortly before a trip?

**A.** I haven't thought about that. Your call.

**Q14.** What time zone is the club in, so that emails can show local times (for example Europe/London)?

**A.** Europe/London. Set it once as `timezone` in `config.json` and use it for every time sent or shown, so that 9:00 means 9:00.

**Q15.** Can organisers sign up for trips and take up places like any other member?

**A.** I haven't thought about that. Your call.

**Q16.** Do organisers need to add someone to a trip, or take someone off it, on that person's behalf (for example after a phone call)?

**A.** Yes, some members phone. An organiser signs them up or drops them out by putting `member_id` in the body, and the member is emailed.

**Q17.** Can members bring guests who take up places?

**A.** Yes, one named guest per trip, and the guest takes a place. Partners come along, and more than one would crowd members out. Call the field `guest_name`. A booking with a guest counts 2 in `places_taken`.

**Q18.** Can a member be signed up for two trips on the same day or at overlapping times?

**A.** I haven't thought about that. Your call.

**Q19.** Should ordinary members be able to see who else is going on a trip (for example names only), or just the number of places taken?

**A.** A member who has a place sees the others going as first name and initial, like `{"name": "Mary O."}` in a `going` list. A member without a place sees only how many are going. Full names and phone numbers are for organisers only.

**Q20.** Do any members share an email address (a couple, say)?

**A.** Every member has their own address. A second member with the same address is refused. Addresses are compared ignoring case and spaces.

**Q21.** When an organiser removes a member, should their name and phone number be erased completely, or kept in the records of past trips?

**A.** Kept. They're switched off, not deleted, and past trips still show them. The club wants its trip history.

**Q22.** When a member is removed, should they be emailed about it?

**A.** No, the removed member gets no mail.

**Q23.** Should cancelled trips and past trips still appear in the trip list?

**A.** Cancelled trips stay in the list marked cancelled, with `"cancelled": true`, so nobody is left wondering. Past trips are left out unless someone asks for them.

**Q24.** Can a cancelled trip ever be reinstated, or would the organiser just create a new one?

**A.** I haven't thought about that. Your call.

**Q25.** How long should an emailed login link stay usable (my suggestion: 30 minutes, one use only)?

**A.** No. It should work for 7 days and more than once. Members open mail days late and click twice, and nothing here is worth stealing.

**Q26.** Once logged in, how long should a member stay logged in before needing a new link (my suggestion: 30 days)?

**A.** 90 days. Every new link is one more chance for them to get stuck.

**Q27.** If one place is free and the first person waiting has a guest (so needs two), should the place go to the next person waiting who fits, or be held until two are free? (I suggest: give it to the next who fits; the pair keep their position.)

**A.** Give it to the next person who fits, and the pair keep their place at the front. An empty seat is worse than a skipped turn.

**Q28.** Can a member who is already signed up or waiting add, change or remove their guest without losing their place? And if the trip is full when someone with a place wants to add a guest, should that be refused? (I suggest: yes, and refused.)

**A.** Adding a guest after signing up is just signing up again with `guest_name`, a second `POST /trips/{id}/signup`, and they keep their place. Changing or removing a guest I haven't thought about, so that's your call. If the trip is full when they add a guest, refuse it with a plain message and leave the booking as it was, because a guest never waits on their own.

**Q29.** In the last 24 hours, if a place is free but people are still waiting, what happens to someone new who signs up: do they get the place straight away, or join the end of the waiting list and get the same "place free, accept it" email? (I suggest: join the list.)

**A.** I haven't thought about that. Your call.

**Q30.** When an organiser signs a member up for a trip that is already full, should the member go on the waiting list like anyone else, or should the organiser be able to put them on over the limit? (I suggest: waiting list like anyone else.)

**A.** The waiting list, like anyone else. First come, first served holds whoever does the clicking.

**Q31.** Where should `config.json` live: next to `server.py` in the code, or in the data folder (`DATA_DIR`)? (I suggest: next to `server.py`, with an optional copy in `DATA_DIR` that overrides it.)

**A.** Neither of those. It lives in the data folder, as `DATA_DIR/config.json`, not with the code, because the committee will argue about the numbers and nobody should have to touch the code to change them.
