# Questions put to the client, and the client's answers

**Q1.** When a member drops out of a full trip and people are waiting, should the first person on the waiting list be promoted automatically (and emailed)?

**A.** Yes. The freed place goes to the first person waiting, automatically, and they get an email. It's fair, and it's no work for the organiser.

**Q2.** If an organiser raises a trip's places, should waiting people be promoted automatically up to the new capacity, and if places are lowered below the number going, should anyone be removed or should the existing people keep their places?

**A.** When places are raised, the people waiting move up by the normal rules, and each one gets an email. When places are cut below the number going, nobody is removed. The trip is over-full, takes no more sign-ups, and the organiser sorts it out, because the tool doesn't throw anyone off a trip by itself.

**Q3.** How long before a trip starts should the reminder be sent, and should it go only to people who are going (not those waiting)?

**A.** One reminder, two days before, at 09:00 club time, and only to people with a place. It should say how to drop out. Two days leaves time to fill a freed place before the last 24 hours, and the days and hour go in the config as `reminder_days` and `reminder_hour`.

**Q4.** How long should a login link stay valid, and can it be used only once?

**A.** Seven days, and it can be used more than once. Members open their mail days late and click twice, and nothing here is worth stealing.

**Q5.** What should happen if someone requests a login link for an email that is not a member: refuse with an error, or answer 200 and send nothing?

**A.** Answer 200 and send nothing, with exactly the same reply a member would get. Otherwise anyone can find out who's in the club.

**Q6.** When an organiser removes a member, should their trip places and waiting spots be released (promoting others), and should their sessions stop working immediately?

**A.** Yes. They're switched off, not deleted, so they can't log in. Their places on future trips are freed and passed on by the usual rules, and past trips still show them. They don't get an email about it.

**Q7.** When a trip is cancelled, should everyone going or waiting be emailed, and should the trip remain visible in GET /trips (marked cancelled) or be hidden?

**A.** Yes, email everyone who was going or waiting. The trip stays in the list with `cancelled: true`, because a trip that vanishes makes people phone.

**Q8.** Should signing up be refused for trips that have already started or been cancelled, and should starts_at be refused if in the past when creating a trip?

**A.** Signing up for a trip that has started is refused. For signing up to a cancelled trip, and for a past starts_at when creating a trip, I haven't thought about that. Your call.

**Q9.** If a member who is already going or waiting signs up again, should that be an error or just return their current status?

**A.** Not an error. Return 200 with their current state, the same place or the same waiting position, and take no second place. They click twice, and an error makes them phone.

**Q10.** If an organiser changes a trip's starts_at, should going and waiting people be emailed and the reminder moved to the new time?

**A.** I haven't thought about that. Your call.

**Q11.** Can organisers create other organisers through POST /members with organiser true, and may an organiser remove themselves or the last organiser?

**A.** I haven't thought about that. Your call.

**Q12.** Should members be limited to a trip's going/waiting lists being hidden (only seeing counts), as the contract implies, with phone numbers visible to organisers only?

**A.** Not quite. A member who has a place sees the others going as first name and initial, like `going: [{"name": "Mary O."}]`. A member without a place sees only how many are going. Phone numbers and full names are for organisers only, because phone numbers must not get around.

**Q13.** Should email addresses be unique and case-insensitive, with a duplicate member creation refused with 409?

**A.** Yes, every member has their own address. Compare addresses ignoring case and spaces, and refuse a second member with the same address.

**Q14.** Should a member who was dropped from a waiting list or dropped out and later signs up again go to the back of the waiting list?

**A.** Yes, they go to the back.

**Q15.** Should members receive a confirmation email on signing up, on moving from waiting to going, on dropping out, and on trip changes, or only on the events that affect them without their own action?

**A.** The one that matters most is that a member who is moved up from the waiting list gets an email, since they didn't do it themselves. Ask me about specifics.

**Q16.** How long should a session last before it expires?

**A.** Ninety days. They shouldn't have to keep logging in.

**Q17.** Is it acceptable that GET /trips includes past and cancelled trips, or should past trips be omitted?

**A.** Leave past trips out unless someone asks for them, and list the rest soonest first. Cancelled trips stay in the list, marked cancelled.

**Q18.** Are places required to be a positive integer (is 0 allowed), and should invalid input return 400?

**A.** I haven't thought about that. Your call.
