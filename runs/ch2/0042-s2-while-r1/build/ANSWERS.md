# Questions put to the client, and the client's answers

**Q1.** When a place frees up, does the first person waiting get it automatically, or are they offered it and have to accept within some time limit (and if so, how long, and what if they don't)?

**A.** Automatically. The first person waiting goes straight on the trip and is emailed. It's fair, and it's no work for the organiser.

**Q2.** Is there a cut-off before a trip after which members can no longer sign up? If so, how long before the start?

**A.** Only the start itself. Nobody can sign up once the trip has started.

**Q3.** Is there a cut-off after which members can no longer drop out themselves, or can they drop out right up to the start?

**A.** They can drop out right up to the start. I'd rather they tell us late than not at all.

**Q4.** If someone drops out late (say in the last day or two), should the organisers be told by email? If so, how late counts, and which organisers?

**A.** I haven't thought about that. Your call.

**Q5.** Close to the start, should people still be moved up from the waiting list automatically? If not, from what point, and what should happen to the free place?

**A.** No. In the last 24 hours a freed place isn't given out automatically, because someone moved up an hour before may never see it. Everyone waiting is emailed, and the first to accept with `POST /trips/{id}/accept` gets it. The 24 hours is `late_window_hours` in the config.

**Q6.** If an organiser reduces the number of places below the number already going, what should happen: refuse the change, keep everyone (trip is over-full), or move the last to sign up back to the front of the waiting list?

**A.** Keep everyone. The trip is over-full and takes no more sign-ups, and the organiser sorts it out. The tool doesn't throw anyone off a trip by itself.

**Q7.** How long before a trip should the reminder be sent?

**A.** Two days before, at 09:00 club time. That leaves time to fill a freed place before the 24-hour rule starts. Put them in the config as `reminder_days` and `reminder_hour`.

**Q8.** Who gets the reminder: only those with a place, or also those waiting (and the organisers)?

**A.** Only those with a place. It should tell them how to drop out.

**Q9.** If someone gets a place after the reminder time has already passed (late sign-up or promotion), should they still get a reminder straight away, or is the "you have a place" email enough?

**A.** Send them the reminder straight away, once.

**Q10.** If a trip's date or time is changed, what should happen to the people signed up: just an email, or something more (e.g. they must confirm again)? And if a reminder had already gone out, should a new one be sent for the new time?

**A.** I haven't thought about that. Your call.

**Q11.** Which changes to a trip are worth emailing people about: date/time, title, number of places? And do people on the waiting list get those emails too?

**A.** I haven't thought about that. Your call.

**Q12.** When a trip is cancelled, who is emailed (going, waiting, both)? Should cancelled trips still show in the trip list, marked as cancelled?

**A.** Everyone who was going or waiting gets an email. The trip stays in the list marked `cancelled: true`, because a trip that vanishes makes people phone.

**Q13.** Should members get a confirmation email for things they do themselves (signing up, joining the waiting list, dropping out), or only for things that happen to them (promotion, changes, cancellation)?

**A.** I haven't thought about that. Your call.

**Q14.** What time zone should dates and times be written in within emails (e.g. Europe/London)?

**A.** The club's own time zone, set once in the config as `timezone`, which is `Europe/London` if it's not set. Write times as 24-hour HH:MM. Everyone's in one place, so 9:00 must mean 9:00.

**Q15.** Should the trip list include past trips, or only upcoming ones?

**A.** Upcoming trips only, soonest first. Past trips show only if asked for.

**Q16.** Do trips need more information than title, start time and places, such as meeting point, description, or difficulty, to appear in the API and in emails?

**A.** I haven't thought about that. Your call.

**Q17.** May members see who else is going on a trip (names only, no phone numbers), or is that for organisers alone?

**A.** A member who has a place sees the others going as first name and initial, like `{"name": "Mary O."}` in a `going` list. A member without a place sees only how many are going. Phone numbers and full names are for organisers only.

**Q18.** How long should an emailed login link work, and should it work only once?

**A.** Seven days, and it can be used more than once. They open mail days late and click twice, and nothing here is worth stealing.

**Q19.** How long should a member stay logged in before needing a new link?

**A.** 90 days.

**Q20.** When a member is removed, what should happen to their places on upcoming trips (I would free them and move the waiting list up), and should they be emailed about it?

**A.** They're switched off, not deleted. Their places on future trips are freed and passed on by the normal rules, and past trips still show them. The removed member doesn't get an email.

**Q21.** Can a removed member be added again later with the same email, and if so should their history come back?

**A.** I haven't thought about that. Your call.

**Q22.** Can one email address be shared by two members (e.g. a couple), or is it strictly one member per address?

**A.** Strictly one member per address. Compare addresses ignoring case and spaces, and refuse a second member with the same address.

**Q23.** Can members bring guests, or is it one place per member?

**A.** One guest per trip. The guest is named with `guest_name` and takes a place. Partners come along, but more than one guest would crowd members out.

**Q24.** Is there any limit on how many trips a member can be signed up for, or on signing up for two trips at the same time or day?

**A.** I haven't thought about that. Your call.

**Q25.** Do organisers need to be able to add someone to a trip, or take someone off it, on that member's behalf (e.g. someone who phones in)?

**A.** Yes. An organiser can sign a member up or drop them out by sending `member_id` in the body, and the member is emailed. Some members phone.

**Q26.** Do organisers take up one of the places when they go on a trip, and do they sign up like everyone else? Does each trip need a named leader?

**A.** I haven't thought about whether organisers take a place or sign up like everyone else. Your call. Each trip has `contacts`, a list of organisers that starts as the one who made it and can be changed with `PATCH /trips/{id}`. Replies to the trip's mail go to them.

**Q27.** Should a trip with no places left and a long waiting list have any cap on the waiting list?

**A.** I haven't thought about that. Your call.

**Q28.** Is there anything that should stop an organiser from removing themselves or the last remaining organiser? (I would refuse to remove the last one.)

**A.** I haven't thought about that. Your call.

**Q29.** A member signs up with a guest but only one place is free. Should both wait together, or should the member go and the guest wait? And if the first in the waiting list is a pair and only one place frees up, should the next single person be moved up past them, or should the place be held for the pair?

**A.** They wait together. A guest never holds a place on their own, so the member and guest are one booking and go on the trip together or not at all. If a pair is first in line and only one place frees, the next single person behind them gets it and the pair stays first, because an empty seat is worse than a skipped turn.

**Q30.** Can a member who is already signed up (or waiting) add a guest later, or drop just the guest and keep their own place?

**A.** Yes, they can add a guest later with a second `POST /trips/{id}/signup` carrying `guest_name`. On dropping just the guest and keeping their own place, I haven't thought about that. Your call.

**Q31.** Should a guest's name appear to other members who have a place (as first name and initial, like members), and to organisers in the `going` and `waiting` lists?

**A.** Organisers see the guest: the entry in their `going` and `waiting` lists has `guest_name`. Whether other members with a place see the guest's name, I haven't thought about that. Your call.

**Q32.** In the last 24 hours, when a place is free and people are waiting, may someone who is not on the waiting list sign up and take it, or is it kept for those waiting until one of them accepts?

**A.** I haven't thought about that. Your call.
