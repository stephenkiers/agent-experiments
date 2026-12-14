# Questions put to the client, and the client's answers

**Q1.** When a place frees up on a full trip, should the first person waiting be moved in automatically (and emailed), or offered the place and asked to confirm within a time limit?

**A.** Moved in automatically, and they get an email saying so. It's fair and it's no work for the organiser.

**Q2.** Is there a cut-off before a trip after which members can't sign up or drop out on their own (for example 24 hours before, or only once it has started), and if so how long?

**A.** No earlier cut-off: nobody can sign up once the trip has started. Dropping out after the start is refused too, with a plain message that the trip has started, and they still show as going.

**Q3.** Do late drop-outs or no-shows need any consequence or record (for example organisers being told of a late drop-out, or the member losing priority)?

**A.** I haven't thought about that. Your call.

**Q4.** Should organisers be able to add or remove a particular member on a trip, including adding someone beyond the limit or moving someone up the waiting list?

**A.** Yes, an organiser can sign a member up or drop them out on their behalf, by putting `member_id` in the body, and the member gets an email. Some members phone rather than use it. Going over the limit or reordering the waiting list I haven't thought about. Your call.

**Q5.** If an organiser reduces places below the number already going, what should happen: refuse the change, move the last to sign up to the front of the waiting list, or let the trip stay over-full?

**A.** Let it stay over-full. Nobody is removed, it takes no more sign-ups, and the organiser sorts it out. The tool doesn't throw anyone off a trip by itself.

**Q6.** What should ordinary members see of who else is on a trip: nothing beyond the numbers, names only, or names and phone numbers?

**A.** A member with a place sees the others going as first name and initial, like "Mary O.". A member without a place sees only how many are going. Phone numbers and full names are for organisers only, because the committee doesn't want phone numbers getting around.

**Q7.** When there are several organisers, can every organiser manage every trip and every member, or does each trip have its own leader who alone manages it and sees phone numbers?

**A.** Any organiser can do anything on any trip. Each trip has its own list of `contacts`, chosen from the organisers and starting with whoever made it, and replies to trip mail go to them.

**Q8.** Should organisers get emails when things happen on a trip (drop-outs, someone moved up from the waiting list, trip full), and if so which events and to whom (all organisers or just the trip's creator or leader)?

**A.** I haven't thought about that. Your call.

**Q9.** How long before a trip should the reminder go out, and should it go only to people with a place or also to those waiting?

**A.** Two days before, at 09:00 club time, and only to people with a place. It should say how to drop out, so a freed seat can be filled before the last day. Keep the days and hour as settings, `reminder_days` and `reminder_hour`.

**Q10.** If someone gets a place after the reminder time has already passed, should they get the reminder straight away?

**A.** Yes, send it to them straight away, once.

**Q11.** Which changes to a trip should email people (date/time, title, number of places, cancellation), and should waiting-list members hear about them too?

**A.** A cancellation emails everyone signed up or waiting, and the trip stays in the list with `cancelled: true` so nobody thinks it vanished. The other changes I haven't thought about. Your call.

**Q12.** If a trip's date is moved, should everyone keep their place, and should a new reminder be sent for the new date even if one already went?

**A.** I haven't thought about that. Your call.

**Q13.** Should members get a confirmation email for their own actions (signing up, joining the waiting list, dropping out), or only for changes made by someone or something else?

**A.** I haven't thought about that. Your call.

**Q14.** When a member is removed from the club, should they be dropped from all upcoming trips (with waiting people moved up), logged out immediately, and have their personal details erased or kept for past trip history?

**A.** Switch them off, don't delete them. They can't log in, their places on future trips are freed and passed on to people waiting, and past trips still show them. The club wants its trip history.

**Q15.** Can members be on two trips that overlap or fall on the same day, and is there any limit on how many upcoming trips one person can hold?

**A.** I haven't thought about that. Your call.

**Q16.** Should sign-up for a new trip open immediately, or at a set date and time so everyone gets a fair chance?

**A.** I haven't thought about that. Your call.

**Q17.** Should all members be emailed when a new trip is announced?

**A.** I haven't thought about that. Your call.

**Q18.** How long should a login link stay valid, and should it work only once?

**A.** Seven days, and it can be used more than once. Members open mail days late and click twice, and nothing here is worth stealing.

**Q19.** How long should someone stay logged in before needing a new link (for example 30 days)?

**A.** Ninety days.

**Q20.** Are your existing 200 members to be added one by one through the service, or do you need a bulk import from a list you already have?

**A.** I haven't thought about that. Your call.

**Q21.** Should members be able to view or change their own details (name, phone, email), or do only organisers edit them?

**A.** I haven't thought about that. Your call.

**Q22.** Can a cancelled trip be reinstated, or is cancellation final with a new trip created instead?

**A.** I haven't thought about that. Your call.

**Q23.** Should past and cancelled trips still appear in the trip list for members, or only upcoming ones?

**A.** Past trips are left out unless asked for. Cancelled trips stay in the list marked cancelled, because a trip that vanishes makes people phone.

**Q24.** Besides title, start time and places, do trips need other details now, such as meeting point, description, difficulty or end time?

**A.** I haven't thought about that. Your call.

**Q25.** Are guests or non-members ever allowed on trips (for example a member bringing a friend who takes a place)?

**A.** Yes, a member can bring one guest per trip, named, and the guest takes a place. Call the field `guest_name`, and a booking with a guest counts as 2 in `places_taken`. More than one guest crowds members out.

**Q26.** Should times in emails be shown in your local time, and if so what time zone is the club in?

**A.** Yes, everything in the club's own time zone, set once as `timezone` in the config, which is Europe/London. Write times as 24-hour HH:MM. Everyone is in one place, so 9:00 has to mean 9:00.

**Q27.** Do you need a history of who did what and when (sign-ups, drop-outs, organiser changes) to settle disputes about places?

**A.** Yes, for things an organiser does on someone's behalf or to a trip: record who, what and when, and let organisers read it at `GET /log`. When a member says "I never dropped out", someone has to be able to check.

**Q28.** How long should you keep records of past trips and former members' phone numbers before deleting them?

**A.** I haven't thought about that. Your call.

**Q29.** If a member and guest are first on the waiting list but only one place frees up, should they keep waiting while the next single person moves in, should everyone behind them wait too, or should the member be offered the place without the guest?

**A.** They stay first in line, and the single person behind them takes the one free place. An empty seat is worse than a skipped turn.

**Q30.** If a member with a guest signs up when only one place is left, should they both go on the waiting list, or should the member get the place and the guest wait?

**A.** They both go on the waiting list together. A member and their guest are one booking, and a guest never holds a place or waits on their own.

**Q31.** Can a member add, remove or rename their guest after signing up, without losing their own place or their spot in the queue?

**A.** Adding a guest later is just a second sign-up call with `guest_name` in it. Removing or renaming a guest I haven't thought about. Your call.

**Q32.** You asked for a log of what organisers do, but should members' own sign-ups and drop-outs be recorded in it too, so an "I never dropped out" dispute can be checked?

**A.** I haven't thought about that. Your call.

**Q33.** Should members see the names of a trip's contacts, and if so should they also see the contacts' phone numbers or email addresses so they can reach them?

**A.** I haven't thought about that. Your call.

**Q34.** In the list of who's going that members with a place see, should guests appear (for example as "Guest of Mary O.", or by their own first name and initial), or not at all?

**A.** I haven't thought about that. Your call.

**Q35.** After a trip has started, should organisers still be able to add or drop people on it, for example to correct the record of who actually came?

**A.** I haven't thought about that. Your call.
