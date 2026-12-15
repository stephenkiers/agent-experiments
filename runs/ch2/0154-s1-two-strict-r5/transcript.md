# Questions put to the client, and the client's answers

**Q1.** When someone with a place drops out of a full trip and people are waiting, should the first person on the waiting list automatically get the place (and an email), or should an organiser confirm it?

**A.** Automatically. The first person waiting gets the place and an email, because it's fair and it's no work for the organiser.

**Q2.** If an organiser reduces a trip's places below the number already going, who loses their place (e.g. the most recent signups, moved to the front of the waiting list), should the extra people stay going, or should the change be refused?

**A.** Nobody loses their place, and the change isn't refused. The trip is just over-full and takes no more sign-ups until it's below the new number; the organiser sorts it out. The tool doesn't throw anyone off a trip by itself.

**Q3.** If an organiser increases a trip's places, should waiting people be promoted automatically in order and emailed?

**A.** Yes. They move up by the normal rules, in order, and each one gets an email.

**Q4.** Should signing up for a trip that has already started or been cancelled be refused, and with which status code (e.g. 409)?

**A.** Yes, nobody can sign up once a trip has started. I haven't thought about cancelled trips. The status code is your call.

**Q5.** If a member signs up for a trip they are already on (going or waiting), should that be an error or just return their current status?

**A.** Not an error. It succeeds with a 200 and gives back their current state, including waiting and position, with no second place taken. They click twice, and an error makes them phone.

**Q6.** When a trip is cancelled, should everyone going or waiting be emailed, should signups be refused afterwards, and should reminders stop?

**A.** Yes, everyone going or waiting is emailed, and the trip stays in the list with `cancelled: true` rather than vanishing, because a vanished trip makes people phone. I haven't thought about refusing sign-ups afterwards or stopping reminders. Your call.

**Q7.** How long before a trip should the reminder email go out (e.g. 24 or 48 hours), and should it go only to members who are going, not those waiting?

**A.** Two days before, at 09:00 club time, and only to people with a place, with a line saying how to drop out. Two days gives time to fill a freed place before the last 24 hours. Keep it in the config as `reminder_days` and `reminder_hour`.

**Q8.** How long should a login link stay valid, and should it be single-use?

**A.** Seven days, and it can be used more than once. Members open mail days late and click twice, and nothing here is worth stealing.

**Q9.** How long should a session last before the member must log in again?

**A.** Ninety days. Logging in again is a nuisance for them.

**Q10.** If someone requests a login link for an email that is not a member, should we still return 200 without sending an email (so membership is not revealed), or return an error?

**A.** Return exactly the same reply as for a member, same status and same body, and send nothing. Otherwise anyone can find out who's in the club.

**Q11.** When an organiser deletes a member, should they be removed from all trips (going and waiting), with the waiting list closing up and people promoted, and should the member be emailed?

**A.** They're switched off, not deleted, so they can't log in. Their places on future trips are freed and passed on by the normal rules, and past trips still show them. They get no email. The club wants its trip history.

**Q12.** If an organiser changes a trip's starts_at, should going and waiting members be emailed about the change, and should the reminder be rescheduled to the new time?

**A.** I haven't thought about that. Your call.

**Q13.** Can organisers create other organisers via POST /members with organiser true?

**A.** I haven't thought about that. Your call.

**Q14.** Should an organiser be prevented from deleting themselves or the last remaining organiser?

**A.** I haven't thought about that. Your call.

**Q15.** Should members see their own status (going/waiting/position) on GET /trips and GET /trips/{id}, or the going/waiting lists in any form, or only organisers?

**A.** A member sees their own state in `me`: going, waiting with their own `position`, offered, or none. They don't see how long the waiting list is or who's on it. A member with a place also sees who else is going as a `going` list of names like "Mary O.". Phone numbers and full names are for organisers only.

**Q16.** Should GET /trips list cancelled and past trips, and should they carry a 'cancelled' flag, or should only upcoming active trips be listed?

**A.** Cancelled trips stay in the list with `cancelled: true`, so people aren't left wondering. Past trips are left out unless asked for, and the list is soonest first.

**Q17.** Should emails be sent when a member signs up or drops out (confirmation), or only when something changes without their action, like promotion, cancellation or time change?

**A.** I haven't thought about that. Your call.

**Q18.** Can organisers also sign up for trips as members?

**A.** I haven't thought about that. Your call.

**Q19.** Must member emails be unique, and is email matching case-insensitive?

**A.** Yes, every member has their own address, and a second member with the same address is refused. Compare them ignoring case and spaces, so "Ann@x.com" and "ann@x.com" are the same person.

**Q20.** Which fields are required when creating a member and a trip (e.g. is phone optional)?

**A.** I haven't thought about that. Your call.

**Q21.** Is there a limit on places (minimum 1? may places be 0? a maximum?)

**A.** I haven't thought about that. Your call.

**Q22.** If a trip is created with a starts_at in the past, should it be refused?

**A.** I haven't thought about that. Your call.

**Q23.** Should members be able to drop out of a trip after it has started, or within some cut-off period?

**A.** Not after it's started. That's refused with a plain message saying the trip has started, and they stay listed as going. I haven't thought about a cut-off before the start.

**Q24.** Is it fine for places_taken to count only members who are going, not those waiting?

**A.** Yes, only bookings with a place count, not waiting ones. But it counts places, not members, so someone bringing a guest counts as two.

**Q25.** If a trip starts less than the reminder lead time away when someone signs up, should they still get a reminder immediately or none at all?

**A.** If they get a place after the reminder time has passed, send them the reminder at once, just the one time.

**Q26.** Should each person get at most one reminder per trip, even if the clock is moved forward or backward in tests?

**A.** Yes. Each reminder goes out exactly once, whatever happens with restarts or the clock.

**Q27.** Should members be able to log out, or should organisers be able to revoke sessions?

**A.** I haven't thought about that. Your call.

**Q28.** How does a member sign up with a guest: is it an optional `guests` number in the signup body (default 0), and is there a limit per booking, for example one or two guests?

**A.** Not a number. A member can bring one named guest per trip, and the guest takes a place, so send `guest_name` in the sign-up body. One guest is the limit because more than one crowds members out.

**Q29.** When a booking needs more places than are free (for example a member plus a guest when only one place is left), should it wait as a whole, and should a smaller booking further down the list be allowed to take the free place ahead of it?

**A.** Yes, a member with a guest waits as a whole and only moves up when two places are free. Someone behind them who needs one place goes ahead and takes it, and the pair stays first in line. An empty seat is worse than a skipped turn.

**Q30.** Your answer to Q15 mentions an 'offered' state in `me`, but Q1 says the first person waiting simply gets the place automatically. Is there any offer or accept step, or should `me` only ever be going, waiting or none?

**A.** There is an offer step, but only in the last 24 hours before a trip. Then a freed place isn't given automatically: everyone waiting is emailed and the first to accept gets it, with `POST /trips/{id}/accept`. Someone moved up an hour before may never see it, and the seat goes empty.

**Q31.** Can a member who is going drop only their guest and keep their own place, or does dropping out always remove the whole booking?

**A.** I haven't thought about that. Your call.

**Q32.** What time zone is 'club time' for the 09:00 reminder (for example Europe/London, with daylight saving), and should it be a config value too?

**A.** The club's own time zone, set once and used everywhere, in what's shown and what's sent. Put it in the config as `timezone`, an IANA name like Europe/London, which is the default if it's left out, and that takes care of daylight saving. Everyone is in one place, so 9:00 has to mean 9:00.
