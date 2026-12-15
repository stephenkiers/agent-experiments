# Questions put to the client, and the client's answers

**Q1.** When someone drops out of a full trip and people are waiting, should the first person on the waiting list automatically get the place (and an email), or should an organiser confirm it?

**A.** Automatically. The first person waiting gets the place and an email. That's fair and it's no work for the organiser.

**Q2.** When an organiser raises a trip's places, should waiting people be promoted automatically in order? And when places are lowered below the number already going, should anyone be removed, or should the change be refused?

**A.** Yes, when places go up, the people waiting move up by the normal rules and get an email. When places are cut below the number signed up, nobody is removed and the change isn't refused either. The trip is just over-full, takes no more sign-ups, and the organiser sorts it out, because the tool doesn't throw anyone off a trip by itself.

**Q3.** How long before a trip should the reminder email go out (e.g. 24 hours), and should it go to only the people going, not those waiting?

**A.** Two days before, at 09:00 club time, and only to people with a place. Two days leaves time to fill a freed place before the last 24 hours. It should say how to drop out, and the days and hour come from the config as `reminder_days` and `reminder_hour`.

**Q4.** When an organiser removes a member (DELETE /members/{id}), should their trip places be released and waiting people promoted, and should future logins be blocked and sessions ended?

**A.** Switch them off, don't delete them. They can't log in, their places on future trips are freed and passed on to whoever's waiting, and past trips still show them. The club wants its history. They don't get an email about it.

**Q5.** Should a trip cancellation email everyone going and waiting, and should signups to a cancelled trip be refused?

**A.** Yes, everyone signed up or waiting gets an email. The trip stays in the list marked `cancelled: true`, because a trip that just vanishes makes people phone. As for refusing sign-ups to a cancelled trip, I haven't thought about that. Your call.

**Q6.** Who may call POST /login/request: only people already registered as members? If the email is unknown, should it still answer 200 without sending anything (so strangers can't discover who's a member)?

**A.** Only people an organiser has added as members. Nobody registers themselves, because the club knows its members. And yes, give the exact same reply for a stranger as for a member, same status and same body, otherwise anyone can find out who's in the club.

**Q7.** How long should a login link stay valid, and should it work only once? How long should a session last?

**A.** Seven days, and it can be used more than once. Staying logged in lasts 90 days. Members open mail days late and click twice, and nothing here is worth stealing.

**Q8.** Should a member be able to sign up for a trip that has already started or passed, or should that be refused?

**A.** Refused. Nobody signs up for a trip that has started.

**Q9.** Should organisers be able to create other organisers (POST /members with organiser: true), and can an organiser remove themselves or the last remaining organiser?

**A.** I haven't thought about that. Your call.

**Q10.** If a member signs up twice for the same trip (going or waiting), should the second call be refused with an error or just return their current status?

**A.** Just return their current status with a 200, same place or same waiting position as before. They click twice, and an error makes them phone the organiser.

**Q11.** When an organiser changes a trip's start time, should going and waiting members get an email, and should the reminder be rescheduled to the new time?

**A.** I haven't thought about that. Your call.

**Q12.** If a reminder time has already passed when a trip is created or moved (e.g. trip starts in 3 hours), should a reminder be sent immediately, or skipped?

**A.** I haven't thought about that. Your call.

**Q13.** When someone on the waiting list drops out, should the positions of those behind them just shift up? Should members see their own position anywhere other than at signup?

**A.** Yes, the people behind just shift up, with no gaps or repeats in the order. A member sees their own position whenever they look at the trip. Put it in `me` on `GET /trips/{id}`, with `status` set to waiting and their `position`. They don't see how long the list is or who's on it.

**Q14.** Should email addresses be treated as case-insensitive and duplicate member emails refused?

**A.** Yes. Compare addresses ignoring case and spaces, and refuse a second member with the same address. Every member has their own.

**Q15.** What validation do you want for trips: places must be a positive whole number (is 0 allowed), title non-empty, starts_at must be in the future at creation?

**A.** I haven't thought about that. Your call.

**Q16.** Should GET /trips include cancelled trips and past trips, or only upcoming active ones? Should cancelled trips show a flag such as a status field?

**A.** List trips soonest first and leave past ones out unless they're asked for. Cancelled trips stay in the list with `"cancelled": true`, because a trip that vanishes makes people phone.

**Q17.** Should members be able to see who else is going (names only), or only organisers? I'll assume only organisers see names and phones.

**A.** Not quite. A member who has a place sees the others going as first name and initial, like "Mary O.", in a `going` list. A member without a place sees only how many are going. Full names and phone numbers are for organisers only, because phone numbers mustn't get around.
