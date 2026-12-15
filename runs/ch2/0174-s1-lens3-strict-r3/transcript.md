# Questions put to the client, and the client's answers

**Q1.** When someone drops out of a full trip, should the first person on the waiting list be promoted automatically and emailed right away, or should an organiser decide?

**A.** Promote them automatically and email them straight away. It's fair, and it's no work for the organiser.

**Q2.** If the server is stopped and restarted (or crashes), must all trips, signups, waiting lists, sessions and pending reminders survive, and should a reminder that came due while it was down be sent on restart (once only, never twice)?

**A.** Yes, a sign-up that was confirmed must still be there after a crash, because a lost sign-up strands someone. Each reminder goes out exactly once, whatever restarts or clock jumps happen around the reminder time. I haven't thought about sessions. Your call.

**Q3.** How long before a trip should the reminder go out (e.g. 24 hours), and should it go to everyone going only, or also to those on the waiting list?

**A.** Two days before, at 09:00 club time, and only to people with a place. Two days leaves time to fill a freed place before the last 24 hours. Both numbers go in the config as `reminder_days` and `reminder_hour`.

**Q4.** Should a reminder be sent if a member signs up after the reminder time has already passed (e.g. 3 hours before a trip with a 24-hour reminder), and should reminders be sent at all for cancelled trips?

**A.** Yes, if they get a place after the reminder time has passed, send them the reminder at once, one time. I haven't thought about reminders for cancelled trips. Your call.

**Q5.** When an organiser raises a trip's places, should waiting people be promoted automatically in order, and should they be emailed?

**A.** Yes. They move up by the normal rules, in order, and each one gets an email.

**Q6.** If an organiser lowers a trip's places below the number already going, should the change be refused, or should the most recent sign-ups lose their place (moved to the front of the waiting list)?

**A.** Neither. Nobody is removed: the trip is just over-full and takes no more sign-ups, and the organiser sorts it out. The tool doesn't throw anyone off a trip by itself.

**Q7.** When a trip is cancelled, should everyone going and waiting be emailed, should its reminders stop, and should signing up to a cancelled trip be refused?

**A.** Yes, everyone signed up or waiting gets an email, and the trip stays in the list marked `cancelled: true`, because a trip that vanishes makes people phone. I haven't thought about stopping the reminders or refusing sign-ups. Your call.

**Q8.** When an organiser deletes a member, should their trip places be released (promoting waiting people), their sessions and login links stop working immediately, their personal data be erased, and should they get an email?

**A.** Don't delete them, switch them off, because the club wants its trip history. They can't log in any more, their places on future trips are freed and passed on to people waiting, and past trips still show them. They don't get an email.

**Q9.** How long should a login link stay valid, and should it be single-use? (Proposal: 15 minutes, single-use.)

**A.** No, seven days, and they can use it more than once. Members open their email days late and click twice, and nothing here is worth stealing.

**Q10.** How long should a session last before the member must log in again? (Proposal: 30 days, or until logout/member deletion.)

**A.** Ninety days. I don't want them logging in again more often than they have to.

**Q11.** If someone who isn't a member requests a login link, should the reply look identical to a known email (200, no email sent) so membership isn't revealed, or be a visible error?

**A.** Identical: the same status and the same body whether or not the address belongs to a member. Otherwise anyone could find out who's in the club.

**Q12.** Can an organiser create other organisers (POST /members with organiser true), and may an organiser delete or demote themselves or the last remaining organiser?

**A.** I haven't thought about that. Your call.

**Q13.** Should login-link requests be rate-limited per email and per client to prevent mail flooding and token guessing, and is there a preferred limit (e.g. 5 per hour per email)?

**A.** Three links per email address per hour, and addresses that aren't members count too. That stops someone filling a member's inbox. I haven't thought about a per-client limit.

**Q14.** If a member signs up twice for the same trip, or drops out of a trip they aren't signed up for, should that be refused with a 4xx error or quietly return their current status as a no-op?

**A.** Quietly return their current state with a 200, the same as the first time, and don't take a second place. They click twice, and an error makes them phone.

**Q15.** Should a member be allowed to sign up for a trip that has already started or passed, or should that be refused?

**A.** Refuse it. Nobody signs up for a trip that has started.

**Q16.** If an organiser changes a trip's start time, should going members be emailed, and should the reminder be rescheduled (a fresh one sent for the new time if one was already sent)?

**A.** I haven't thought about that. Your call.

**Q17.** Can a member who is on the waiting list drop out of it, and should people behind them move up (with a notification)?

**A.** I haven't thought about that. Your call.

**Q18.** Should members be able to see who else is going on a trip, or only counts, with names and phones visible to organisers only? (Proposal: members see only their own signup status.)

**A.** A member who has a place sees the others going as first name and initial, for example a `going` list of `{"name": "Mary O."}`. A member without a place sees only how many are going. Full names and phone numbers are for organisers only, because phone numbers mustn't get around.

**Q19.** Should GET /trips include cancelled and past trips, or show members only upcoming active ones?

**A.** Soonest first. Past trips are left out unless someone asks for them. Cancelled trips stay in the list, marked as cancelled.

**Q20.** Should members see their own status (going/waiting/position) on a trip in GET /trips/{id}, and have a list of their own trips?

**A.** Yes, they see their own state in a `me` field: going, waiting with their `position`, offered, or none. They don't see how long the waiting list is or who's on it. I haven't thought about a list of their own trips.

**Q21.** Can a member sign up or drop out only for themselves, never for another member (no organiser sign-up on behalf of others in this version)?

**A.** Members act only for themselves, yes, but organisers can sign a member up or drop them out on their behalf by passing `member_id`, and the member gets an email. Some members phone instead.

**Q22.** Should duplicate member emails be refused, and should email matching ignore upper/lower case?

**A.** Yes. Every member has their own address, and a second member with the same address is refused. Compare addresses ignoring case and spaces.

**Q23.** Should there be a way for an organiser to list members, and should trips allow extra details like location or description?

**A.** I haven't thought about that. Your call.

**Q24.** May emails (e.g. 'a place opened up', 'trip cancelled') include only the trip title and time, with no other members' names or details?

**A.** I haven't thought about that. Your call.

**Q25.** Should a member promoted from the waiting list who later drops out receive a confirmation email, and should organisers be notified of anything (e.g. when a trip fills up)?

**A.** I haven't thought about that. Your call.

**Q26.** Should login tokens and sessions be stored only as hashes on disk, with DATA_DIR files readable only by the server's user?

**A.** That's up to you.

**Q27.** Should signups, dropouts, edits, deletions, emails and errors be recorded in a simple log under DATA_DIR (organiser-only, no API), and is plain text to stdout enough?

**A.** I haven't thought about that. Your call.

**Q28.** Should cancelled and past trips keep their attendee list, and how long should personal data (phone numbers, signup history) be retained after a trip? (Proposal: until the member is deleted.)

**A.** I haven't thought about that. Your call.

**Q29.** Should outbox files be kept forever, or is it fine to leave clearing them to someone else, and are there expected volume limits to plan for?

**A.** I haven't thought about that. Your call.

**Q30.** Which timezone is 'club time' for the 09:00 reminder (e.g. Europe/London, with daylight saving), or should I use UTC?

**A.** Not UTC. Every time is in the club's own time zone, set once as `timezone` in `config.json`, and it defaults to `Europe/London` if it isn't set. Everyone is in one place, so 9:00 has to mean 9:00.

**Q31.** You listed 'offered' as a possible `me` state, but waiting people are promoted automatically with no accept step. Should I treat 'offered' as never used, or is there some offer/accept step I've missed?

**A.** There is an accept step. In the last 24 hours before a trip, a freed place isn't given automatically. Everyone waiting is emailed, and the first to accept with `POST /trips/{id}/accept` gets it. Someone moved up an hour before might never see the email, and then the seat goes empty.

**Q32.** If an organiser later re-adds someone whose account was switched off (same email), should that bring back the old member with their history, or be refused as a duplicate?

**A.** I haven't thought about that. Your call.
