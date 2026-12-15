# Questions put to the client, and the client's answers

**Q1.** Should login links be sent only to members an organiser has already added, or can anyone join the club by requesting a link with a new email address?

**A.** Only people an organiser has already added as members. Nobody registers themselves, because the club knows its members and open sign-up invites strangers on to trips.

**Q2.** When a place opens up (a dropout or more places), should the first person waiting be given it automatically, or be offered it and have to confirm within a time limit?

**A.** Given it automatically, and they're emailed. It's fair and it's no work for the organiser.

**Q3.** If you choose to offer available places with a confirmation deadline, should someone who declines or misses that deadline leave the waiting list or stay on it for another offer?

**A.** I'm not offering places with a confirmation deadline. A freed place just goes to the first person waiting, so declining or missing a deadline doesn't come up.

**Q4.** Can a member book only their own place, or must they be able to book places for guests or family members too?

**A.** A member can bring one named guest per trip, and the guest takes a place. Partners come along, but more than one would crowd members out. Put it on the sign-up as `guest_name`.

**Q5.** Does each member have a separate email address, or must the service support separate memberships for people who share one?

**A.** Every member has their own address. Compare addresses ignoring case and spaces, and refuse a second member with the same address.

**Q6.** Who should be allowed to grant or remove organiser access: any organiser, or only a designated administrator such as the club's first organiser?

**A.** I haven't thought about that. Your call.

**Q7.** Can every organiser manage every trip and member, or should some actions be restricted to particular organisers?

**A.** Any organiser can do anything on any trip. There are only six of them, and none of them has spare time to wait on someone else.

**Q8.** Do organisers need to add or remove other people on a particular trip, such as signing up someone who phoned in or taking someone off the list?

**A.** Yes. An organiser can sign a member up or drop them out on their behalf, and the member is emailed. Some members phone in. The organiser's call carries `member_id`.

**Q9.** Can organisers sign up for trips and take a place like any other member?

**A.** I haven't thought about that. Your call.

**Q10.** Is there a cut-off before a trip after which members can't drop out, or after which dropouts are handled differently (e.g. no automatic promotion, or the organiser is told)?

**A.** In the last 24 hours before a trip, a freed place isn't given out automatically. Everyone waiting is emailed and the first to accept gets it, through `POST /trips/{id}/accept`. Someone moved up an hour before might never see the email, and then the seat goes empty.

**Q11.** Should sign-ups close at some point before the trip, for example at the start time or a day before?

**A.** Nobody can sign up once the trip has started. That's the only cut-off.

**Q12.** What trip details besides title, start time and capacity are needed, such as a meeting point or an organiser's contact details?

**A.** I haven't thought about that. Your call.

**Q13.** When a trip's date or time changes, should existing bookings stay confirmed, or should members have to confirm again?

**A.** I haven't thought about that. Your call.

**Q14.** If an organiser reduces the places below the number already going, should the change be refused, should the last to get places move to the top of the waiting list, or should everyone keep their place with the trip over capacity?

**A.** Everyone keeps their place and the trip is over-full. It takes no more sign-ups, and the organiser sorts it out. The tool doesn't throw anyone off a trip by itself.

**Q15.** Is cancelling a trip permanent, or should organisers be able to reinstate it with its original bookings and waiting-list order?

**A.** I haven't thought about that. Your call.

**Q16.** Which trip changes should be emailed to people (date/time, title, places, cancellation), and should the waiting list get them too?

**A.** A cancellation is emailed to everyone signed up or waiting, and the trip stays in the list marked `cancelled: true`. A trip that vanishes makes people phone. I haven't thought about the other changes. Your call.

**Q17.** How long before a trip should the reminder be sent?

**A.** Two days before, at 09:00 club time. That leaves time to fill a freed place before the last-24-hours rule starts. Both numbers are settings, `reminder_days` and `reminder_hour`.

**Q18.** Who should get the reminder: only people with a place, or also those on the waiting list?

**A.** Only people with a place. The reminder also tells them how to drop out.

**Q19.** Do any trips need priority or restrictions, such as members who missed out last time or a sign-up opening date?

**A.** No. First come, first served, because that's fair and people can see it.

**Q20.** Is there any limit on how many trips a member can be signed up to, or a rule against two trips at overlapping times?

**A.** I haven't thought about that. Your call.

**Q21.** Is the waiting list unlimited, or should organisers be able to cap its size?

**A.** I haven't thought about that. Your call.

**Q22.** Should members be able to see who else is going on a trip (names only, say), or only the numbers?

**A.** A member with a place sees the others going as first name and initial, like "Mary O." A member without a place sees only how many are going. Full names and phone numbers are for organisers only, because phone numbers must not get around.

**Q23.** Should ordinary members see their own status (going, or waiting and at what position) when they view trips?

**A.** Yes. A member sees their own state: going, waiting with their own position, offered, or none. Put it under `me`, with `position` when they're waiting. They don't see how long the waiting list is or who's on it.

**Q24.** Should waiting members be emailed whenever their queue position changes, or only when they get a place?

**A.** I haven't thought about that. Your call.

**Q25.** Should people still on the waiting list receive an email when they can no longer get a place?

**A.** I haven't thought about that. Your call.

**Q26.** Should members get a confirmation email for things they do themselves (signing up, joining the waiting list, dropping out), or only for things that happen to them?

**A.** I haven't thought about that. Your call.

**Q27.** Should organisers be emailed about anything, such as a dropout close to the trip or a trip filling up?

**A.** I haven't thought about that. Your call.

**Q28.** When a new trip is created, should all members be emailed about it?

**A.** I haven't thought about that. Your call.

**Q29.** Who should be able to update a member's name, phone number or email address after they are added: the member, organisers, or both?

**A.** I haven't thought about that. Your call.

**Q30.** Must members have a name and phone number recorded before they can book a trip?

**A.** I haven't thought about that. Your call.

**Q31.** When an organiser removes a member, should they be dropped from all upcoming trips (promoting people from the waiting list), and should they be emailed?

**A.** Yes, their places on upcoming trips are freed and passed on to the people waiting by the usual rules. They aren't emailed.

**Q32.** Should a removed member's name and phone be erased entirely, or kept in records of past trips?

**A.** Kept. A removed member is switched off, not deleted, and past trips still show them, because the club wants its trip history.

**Q33.** Must the service prevent removal of the last organiser?

**A.** I haven't thought about that. Your call.

**Q34.** Should newly added members receive a welcome email explaining how to log in?

**A.** I haven't thought about that. Your call.

**Q35.** How long should an emailed login link remain usable, and should it work only once?

**A.** Seven days, and it can be used more than once. Staying logged in lasts 90 days. Members open their mail days late and click twice, and nothing here is worth stealing.

**Q36.** Should the emails show trip times in UK time, another local time zone, or is UTC acceptable?

**A.** The club's own time zone, set once as `timezone` in `config.json`. It defaults to Europe/London. Everyone is in one place, so 9:00 has to mean 9:00.

**Q37.** If an organiser changes a trip's start time after the reminder has gone out, should a new reminder be sent for the new time?

**A.** I haven't thought about that. Your call.

**Q38.** If the service is offline when a reminder is due, should it send the missed reminder when it restarts, provided the trip has not started?

**A.** Yes. Each reminder is sent exactly once, whether the server restarted or not.

**Q39.** Should organisers be allowed to change or cancel trips after they have started?

**A.** I haven't thought about that. Your call.

**Q40.** Should past trip data and members' phone numbers be deleted after a certain period?

**A.** I haven't thought about that. Your call.

**Q41.** When a member signs up with a guest but only one place is available, must they get two places together (so both wait), or can the member take the place while the guest waits?

**A.** They need two places together, so both wait. A member and their guest are one booking, and the guest never holds or waits for a place on their own.

**Q42.** If the first waiting booking needs two places and only one is free, should that place stay empty until both can join, or go to the next booking that fits?

**A.** It goes to the next booking that fits. The pair stays first in line and moves up when two places are free, because an empty seat is worse than a skipped turn.

**Q43.** During the last 24 hours, are freed places reserved for waiting members to accept, or can someone who wasn't already waiting claim one through a new signup?

**A.** I haven't thought about that. Your call.

**Q44.** Should members be able to add or remove a guest after signing up without cancelling and rejoining? If so, how should this affect their confirmed place or waiting-list priority, and how should they do it through the API?

**A.** I haven't thought about that. Your call.

**Q45.** When someone else accepts the last available place, should the other invited members return to waiting in their original order and be eligible for the next vacancy?

**A.** Yes. Nobody was taken off the waiting list by the offer, so they stay where they were. As soon as the place is taken, everyone else who was offered it gets an email saying it has gone.

**Q46.** If a freed place is taken and another becomes available later in the last 24 hours, should the remaining waiting members receive another email invitation?

**A.** Yes. Inside the last 24 hours every freed place works the same way: everyone waiting is emailed and the first to accept gets it, through `POST /trips/{id}/accept`. Someone moved up at the last minute might never see the email.

**Q47.** If someone gets a place after the scheduled reminder time but before the trip starts, should they receive a reminder immediately as well as their booking confirmation?

**A.** Yes, the reminder goes to them at once, one time only. They should get the drop-out wording like everyone else with a place.
