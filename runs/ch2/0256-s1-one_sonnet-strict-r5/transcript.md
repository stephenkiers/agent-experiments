# Questions put to the client, and the client's answers

**Q1.** When someone drops out of a full trip and people are waiting, should the first person on the waiting list automatically get the place (and an email), or should an organiser decide?

**A.** Automatically. The first person waiting gets the place and an email. It's fair and it's no work for the organiser.

**Q2.** How long before a trip should the reminder email be sent (e.g. 24 hours), and should it go only to people who are going, not those waiting?

**A.** Two days before, at nine in the morning club time, and only to people who have a place. It should say how to drop out, because two days gives us time to fill the seat. Keep the days and the hour in the config as `reminder_days` and `reminder_hour`, because the committee will argue about them.

**Q3.** If an organiser raises the number of places on a trip, should people on the waiting list be promoted automatically to fill the new places?

**A.** Yes. They move up by the normal rules and get the usual email.

**Q4.** If an organiser lowers the number of places below the number of people already going, should that be refused, or should the most recent sign-ups be moved to the waiting list?

**A.** Neither. Nobody is removed. The trip is just over-full and takes no more sign-ups, and the organiser sorts it out. The tool doesn't throw anyone off a trip by itself.

**Q5.** When a trip is cancelled, should everyone going or waiting get an email, and can members still sign up for a cancelled trip (I assume not)?

**A.** Yes, everyone signed up or waiting gets an email. The trip stays in the list marked `cancelled: true`, because a trip that vanishes makes people phone. As for signing up to a cancelled trip, I haven't thought about that. Your call.

**Q6.** If an organiser changes a trip's start time, should going and waiting people be emailed, and should the reminder move to the new time?

**A.** I haven't thought about that. Your call.

**Q7.** When an organiser removes a member, should that member's places be released (promoting people from the waiting list) and their sessions ended, and should they get an email?

**A.** They're switched off, not deleted, so they can't log in any more. Their places on future trips are freed and passed on in the usual way, and past trips still show them. They don't get an email.

**Q8.** Should login links expire, and can each be used only once? If so, how long should they last (e.g. 15 minutes), and how long should a session last?

**A.** A link works for seven days and can be used more than once. Staying logged in lasts 90 days. Members open their mail days late and click twice, and nothing here is worth stealing.

**Q9.** If someone requests a login link for an email address that isn't a member, should the server still reply 200 without sending anything (to avoid revealing who is a member), or return an error?

**A.** Same reply either way, same status and same body. Otherwise anyone can find out who's in the club.

**Q10.** Can an organiser make other members organisers (via POST /members with organiser true), and may an organiser remove themselves or the last remaining organiser?

**A.** I haven't thought about that. Your call.

**Q11.** Should signing up twice for the same trip be refused with an error, or just return the person's current status unchanged?

**A.** No error. Just return 200 with their current state, the same as the first time. They click twice, and an error makes them phone.

**Q12.** Should members be blocked from signing up for a trip that has already started or been cancelled, and from dropping out after it has started?

**A.** Yes, nobody can sign up once a trip has started. Dropping out after the start is refused too, with a plain message saying the trip has started, and they stay listed as going. As for sign-ups on cancelled trips, I haven't thought about that. Your call.

**Q13.** Can members see who else is going, or only the counts? I assume only organisers see names and phone numbers, as the contract says.

**A.** Not quite. A member who has a place sees the others going as first name and initial, like `going` as a list of `{"name": "Mary O."}`. Full names and phone numbers are for organisers only. A member without a place sees only how many are going.

**Q14.** Should places_taken count only the people going (not those waiting)? And should GET /trips include cancelled trips, marked as cancelled, or hide them?

**A.** Yes, `places_taken` counts the people going, and a booking with a guest counts as two. Cancelled trips stay in the list, marked `cancelled: true`. A trip that vanishes makes people phone.

**Q15.** Should a member whose signup is on the waiting list get an email when their position changes, or only when they are given a place?

**A.** I haven't thought about that. Your call.

**Q16.** Should a member be allowed to be created with an email that already exists (refuse with 409), and should email matching ignore upper/lower case?

**A.** Refuse it. Every member has their own address, and addresses are compared ignoring case and spaces.

**Q17.** If a trip is created with a start time in the past, or with zero or negative places, should it be refused?

**A.** I haven't thought about that. Your call.

**Q18.** Should members get a confirmation email for their own signup and dropout, or only for changes they didn't cause (promotion from waiting list, cancellation, time change)?

**A.** I haven't thought about that. Your call.

**Q19.** If a trip starts less than the reminder lead time away when someone signs up or it is created, should a reminder still be sent right away, or skipped?

**A.** Send it to them right away, just once.

**Q20.** What is the club's time zone for the 9:00 reminder (for example Europe/London, which changes with daylight saving), or should I treat 'club time' as fixed UTC?

**A.** Not UTC. Every time uses the club's own time zone, set once in `config.json` as `timezone`, and Europe/London if it isn't set. Everyone is in one place, so 9:00 has to mean 9:00 on their clock.

**Q21.** A booking with a guest counts as two places, but the contract's signup body is just `{}`. How should a member say they're bringing a guest: an optional `"guests": 1` field in the signup body? Is one guest the maximum, and can they add or remove the guest later?

**A.** Not a count. The sign-up body carries the guest's name as `guest_name`, because the guest is a named person who takes a place. One guest per trip is the most: partners come along, and more than that crowds members out. As for adding or removing the guest later, I haven't thought about that. Your call.

**Q22.** If a guest booking needs two places but only one is free, should that member go on the waiting list, and when a place frees up should the waiting list be strictly in order (the first person waits until their whole booking fits) or may the server skip ahead to the next person who fits?

**A.** Yes, they wait. When only one place frees up, the next person who needs just one place gets it, and the pair stays first in line until two places are free. An empty seat is worse than a skipped turn.
