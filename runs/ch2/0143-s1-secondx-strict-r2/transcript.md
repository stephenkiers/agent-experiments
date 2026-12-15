# Questions put to the client, and the client's answers

**Q1.** Is membership limited to people an organiser has added, or can someone join the club by requesting a login link with a new email address?

**A.** Only people an organiser has added. Nobody registers themselves, because the club knows its members and open sign-up invites strangers on to trips.

**Q2.** When a place frees up on a full trip, should the first person waiting get it automatically, or be offered it and have to accept within a time limit (and if so, how long)?

**A.** Automatically. The first person waiting gets it and is emailed. It's fair and it's no work for the organiser.

**Q3.** Can a member book places for guests, family or other household members, or does each participant need their own membership and booking?

**A.** A member may bring one guest per trip, named, and the guest takes a place. Partners come along, but more than one would crowd members out. Call the field `guest_name`, and a booking with a guest counts as 2 in `places_taken`.

**Q4.** Does every member have a unique email address, or must the service support people who share an address but book places separately?

**A.** Every member has their own address. Compare addresses ignoring case and spaces, and refuse a second member with the same one.

**Q5.** Should waiting-list priority always follow sign-up order, or are there circumstances where some members get priority?

**A.** Sign-up order. First come, first served, and a member should be able to see where they stand. Ask me about specifics.

**Q6.** Is there a cut-off for dropping out (for example, no dropping out in the last 48 hours), and if someone drops out late, should the waiting list still move up?

**A.** I haven't thought about a cut-off. Your call. In the last 24 hours a freed place isn't handed out automatically. Everyone waiting is emailed and the first to accept gets it, because someone moved up an hour before may never see it. Accepting is `POST /trips/{id}/accept`.

**Q7.** If places must be accepted, what should happen to someone's waiting-list entry when they decline an offer or let it expire?

**A.** I haven't thought about that. Your call.

**Q8.** Are there any limits on who can join a trip, such as a maximum number of upcoming trips per member, no overlapping trips, or paid-up membership?

**A.** I haven't thought about that. Your call.

**Q9.** Until when can members sign up: right up to the start time, or does sign-up close some time before?

**A.** Right up to the start. Nobody can sign up once the trip has started.

**Q10.** Should trips open for bookings as soon as they are created, or do organisers need to set a future booking opening time?

**A.** I haven't thought about that. Your call.

**Q11.** Can every organiser manage every trip and member and see participants' contact details, or should some be restricted (for example, to trips they are responsible for)?

**A.** Any organiser can do anything on any trip. We're six volunteers and we cover for each other. Phone numbers and full names are for organisers only.

**Q12.** Can organisers add or remove a particular person on a trip themselves (for example, someone who phones in), and may they go over the place limit when doing so?

**A.** Yes. An organiser can sign a member up or drop them out on their behalf, and the member is emailed, because some members phone. Pass `member_id` in the body. On going over the limit, I haven't thought about that. Your call.

**Q13.** Is cancelling a trip permanent, or should organisers be able to reinstate it with its previous bookings and waiting order?

**A.** I haven't thought about that. Your call.

**Q14.** If an organiser moves a trip's date, should everyone keep their place and waiting position, and should a fresh reminder be sent for the new date?

**A.** I haven't thought about that. Your call.

**Q15.** If an organiser reduces the number of places below the number already going, should the latest sign-ups be moved to the top of the waiting list, should everyone keep their place, or should the change be refused?

**A.** Everyone keeps their place. The trip is over-full, takes no more sign-ups, and the organiser sorts it out. The tool doesn't throw anyone off a trip by itself.

**Q16.** If an organiser changes a trip after the drop-out deadline, should affected members be allowed to withdraw despite that deadline?

**A.** I haven't thought about that. Your call.

**Q17.** Which changes to a trip should be emailed (title, date/time, number of places, cancellation), and should people on the waiting list be told too?

**A.** A cancellation is emailed to everyone signed up or waiting, and the trip stays in the list marked `cancelled: true`. A trip that vanishes makes people phone. I haven't thought about the other changes. Your call.

**Q18.** Which of a member's own actions should trigger a confirmation email (signing up, joining the waiting list, dropping out), in addition to things that happen to them such as being moved up?

**A.** I haven't thought about that. Your call.

**Q19.** How long before a trip should the reminder go out, and should people on the waiting list get any message at that point?

**A.** One reminder, 2 days before at 09:00 club time, only to people with a place, saying how to drop out. Two days gives time to fill a freed place before the 24-hour rule starts. The waiting list gets nothing. Those numbers live in config as `reminder_days` and `reminder_hour`.

**Q20.** Should ordinary members be able to see who else is going on a trip, or only how many places are taken?

**A.** A member who has a place sees the others going as first name and initial, like "Mary O.". A member without a place sees only how many are going. Phone numbers must not get around.

**Q21.** Who should be able to update a member's name, phone number or email address: the member, organisers, or both?

**A.** I haven't thought about that. Your call.

**Q22.** Do trips need any other information for members, such as a description, meeting point or end time?

**A.** I haven't thought about that. Your call.

**Q23.** Do organisers also go on trips as ordinary participants, taking up a place like anyone else?

**A.** I haven't thought about that. Your call.

**Q24.** If someone drops out and then signs up again, do they simply go to the back of the queue?

**A.** Yes, they go to the back.

**Q25.** Besides the first organiser, can organisers promote or demote other members, or is it enough to set this when a member is added?

**A.** I haven't thought about that. Your call.

**Q26.** When a member is removed from the club, should they be dropped from all future trips (with the waiting list moving up), and should they get an email about it?

**A.** They're switched off, not deleted. Their places on future trips are freed and passed on by the normal rules, and past trips still show them. They don't get an email.

**Q27.** Is there personal data you want deleted when a member leaves or after a trip is over (for example, phone numbers or trip history)?

**A.** Nothing deleted. A member who leaves is switched off, not deleted, because the club wants its trip history.

**Q28.** Must members provide a name and phone number before they can sign up for trips?

**A.** I haven't thought about that. Your call.

**Q29.** How long should an emailed login link work, can it be used more than once, and how long should a member stay logged in afterwards?

**A.** Seven days, usable more than once, and staying logged in lasts 90 days. Members open mail days late and click twice, and nothing here is worth stealing.

**Q30.** Should organisers be emailed about anything, such as a late drop-out or a trip filling up, and if so which organisers?

**A.** I haven't thought about that. Your call.

**Q31.** Should waiting members get an email whenever their queue position changes, even if they have not been offered or given a place?

**A.** I haven't thought about that. Your call.

**Q32.** Should adding a member automatically send them a welcome email with a login link?

**A.** I haven't thought about that. Your call.

**Q33.** Your members already exist somewhere: is adding them one at a time through the organiser screen enough, or do you need a bulk import?

**A.** I haven't thought about that. Your call.

**Q34.** If someone signs up, or gets a place from the waiting list, after the reminder time has already passed, should they get a reminder straight away?

**A.** Yes, send it to them straight away, once.

**Q35.** Should organisers be able to enter, change or cancel trips that are in the past or have already started, or should creating and editing be limited to future trips?

**A.** I haven't thought about that. Your call.

**Q36.** Should the trip list include past and cancelled trips, or only upcoming ones?

**A.** Upcoming ones, soonest first, with past trips left out unless asked for. A cancelled trip stays in the list marked cancelled, because a trip that vanishes makes people phone.

**Q37.** What time zone should dates and times be shown in within emails (for example UK time)?

**A.** The club's own time zone, set once and used everywhere, because "9:00" must mean 9:00. It's `timezone` in `config.json`, `Europe/London` if absent, with times written as 24-hour HH:MM.

**Q38.** Must a member and their guest always get places together, or, if only one place is available, can the member take it while the guest waits or is left out?

**A.** They go together. A member with a guest moves up only when two places are free, and someone behind them who needs one place goes ahead, because an empty seat is worse than a skipped turn.

**Q39.** If the first waiting booking needs two places but only one is free, should that place be held for them until a second is available, or go to the next booking that fits?

**A.** It goes to the next booking that fits, and the pair stays first in line. I'd rather they skip a turn than have a seat sit empty.

**Q40.** During the last 24 hours, should freed places be available only to members already on the waiting list who accept them, or may someone newly signing up take one too?

**A.** I haven't thought about that. Your call.

**Q41.** If a member adds a guest to an existing booking, should their existing place or waiting position be protected, or should the pair count as a new booking at the back of the queue?

**A.** I haven't thought about that. Your call.

**Q42.** Should members be able to add or remove a guest on an existing booking (including cancelling just the guest's place), or must they drop out and sign up again?

**A.** I haven't thought about that. Your call.

**Q43.** If an organiser increases capacity during the last 24 hours, should the extra places follow the same email-and-accept process as places freed by drop-outs?

**A.** Yes. When an organiser raises the places, people waiting move up by the normal rules, with mail. Inside the last 24 hours the normal rule is that everyone waiting is emailed and the first to accept gets it.

**Q44.** When a capacity reduction leaves a trip over-full, may members still join its waiting list, or should all new sign-ups be refused until it is below capacity?

**A.** They can still join the waiting list. Nobody gets a place until the trip is back below the limit, and the organiser sorts out who goes.
