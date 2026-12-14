# Questions put to the client, and the client's answers

**Q1.** When a place frees up on a full trip, should the first person waiting get it automatically (and be emailed), or be offered it and have to accept within a time limit?

**A.** Automatically. The first person waiting gets the place and is emailed. It's fair and it's no work for the organiser.

**Q2.** If places are offered or filled automatically, should that still happen close to the trip start, and is there a cut-off (e.g. 24 hours before) after which nobody is moved up?

**A.** In the last 24 hours nobody is moved up automatically, because someone moved up an hour before may never see it and the seat goes empty. Instead everyone waiting is emailed and the first to accept gets it, with `POST /trips/{id}/accept`. Keep the 24 as `late_window_hours` in the config.

**Q3.** Can members drop out at any time before the trip, or is there a deadline after which they can't (or need to contact an organiser)?

**A.** Any time before the trip starts. There's no earlier deadline, and a late drop-out is exactly what the last-24-hours rule is there for.

**Q4.** Should signups close at some point before the trip starts, and if so, how long before?

**A.** No, sign-ups stay open until the trip starts. Once it has started nobody can sign up.

**Q5.** How long before the trip should the reminder be sent?

**A.** Two days before, at 09:00 club time. That leaves time to fill a freed place before the last-24-hours rule starts. Put them in the config as `reminder_days` and `reminder_hour`.

**Q6.** Should people on the waiting list also get a reminder, or only those with a place?

**A.** Only those with a place. The reminder is for people who are going.

**Q7.** If someone gets a place after the reminder time has passed, should they get a reminder straight away?

**A.** Yes, send it to them at once, one time only.

**Q8.** If an organiser changes a trip's start time, should the reminder be sent again for the new time, even if one already went out?

**A.** I haven't thought about that. Your call.

**Q9.** If an organiser reduces the number of places below the number already going, what should happen: refuse the change, bump the latest sign-ups to the front of the waiting list, or let the trip stay over-full?

**A.** Let it stay over-full. Nobody is removed, the trip takes no more sign-ups, and the organiser sorts it out. The tool doesn't throw anyone off a trip by itself.

**Q10.** If an organiser increases places, should waiting people be moved up automatically in order?

**A.** Yes. They move up by the normal rules, in order, and each one is emailed.

**Q11.** Which trip changes should email people (title, start time, places, cancellation), and should those on the waiting list be told too?

**A.** Cancellation, definitely. Everyone signed up or waiting gets an email, and the trip stays in the list marked `cancelled: true` so nobody has to phone to find out. The other changes I haven't thought about. Your call.

**Q12.** Should members get a confirmation email for their own actions (signing up, joining the waiting list, dropping out), or only when something changes without them doing it?

**A.** I haven't thought about that. Your call.

**Q13.** Should organisers be emailed about anything, such as a dropout close to the trip or a place left unfilled?

**A.** A dropout close to the trip I haven't thought about. A place left unfilled, yes: if a place is still empty a set number of hours before the start, email the trip's contacts. Make that `empty_place_alert_hours`, 6 unless changed.

**Q14.** Can organisers add or remove a particular member on a trip themselves (for example, when someone phones in), even if it's full?

**A.** Yes. An organiser can sign a member up or drop them out for them, by sending `member_id`, and the member gets an email. Some members phone. What happens when the trip is full I haven't thought about. Your call.

**Q15.** If someone drops out and then signs up again, do they go to the back of the queue?

**A.** Yes, they go to the back.

**Q16.** Can a member be signed up for two trips that overlap or fall on the same day?

**A.** I haven't thought about that. Your call.

**Q17.** Is there any limit on how many upcoming trips one member can be on at once?

**A.** I haven't thought about that. Your call.

**Q18.** Can members bring guests, or is it strictly one place per member?

**A.** One guest per trip. The guest is named and takes a place; call the field `guest_name`. Partners come along, and more than one would crowd members out.

**Q19.** When a member is removed from the club, should they be dropped from upcoming trips (with waiting people moved up) and logged out immediately?

**A.** Yes. They're switched off so they can't log in. Their places on future trips are freed and passed on to people waiting in the usual way.

**Q20.** Should a removed member's name and phone be erased from past trip records, or kept for history?

**A.** Kept. They're switched off, not deleted, because the club wants its trip history, so past trips still show them.

**Q21.** Should a removed member be able to be added again later with the same email?

**A.** I haven't thought about that. Your call.

**Q22.** Should ordinary members see who else is going on a trip (names only, say), or just the number of places taken?

**A.** A member who has a place sees the others going as first name and initial, like "Mary O.", in a `going` list. A member without a place sees only how many are going. Full names and phone numbers are for organisers only, because phone numbers must not get around.

**Q23.** Should the trip list include past and cancelled trips, or only upcoming ones?

**A.** Past trips are left out unless someone asks for them. Cancelled trips stay in, marked as cancelled.

**Q24.** Can an organiser also sign up for trips as an ordinary participant?

**A.** I haven't thought about that. Your call.

**Q25.** How long should an emailed login link stay valid, and should it work only once?

**A.** Seven days, and it can be used more than once. Members open their mail days late and click twice, and nothing here is worth stealing.

**Q26.** How long should a member stay logged in before needing a new link?

**A.** Ninety days.

**Q27.** Do you need a way to import your existing 200 members in bulk, or will organisers add them one at a time?

**A.** I haven't thought about that. Your call.

**Q28.** Do trips need any other details, such as a description, meeting point, difficulty or cost?

**A.** I haven't thought about that. Your call.

**Q29.** Are email times shown to members in UK time, or another time zone?

**A.** The club's own time zone, set once in the config as `timezone`, Europe/London if it isn't set. Write times as 24-hour HH:MM. Everyone is in one place, and 9:00 has to mean 9:00.

**Q30.** You mentioned emailing "the trip's contacts" about empty places: who are they (chosen by the organiser for each trip, whoever created it, or all organisers), and can there be more than one?

**A.** Each trip has its own list of contacts chosen from the organisers, and yes, there can be several. It starts as the organiser who made the trip, and you change it with `contacts` on `PATCH /trips/{id}`. If nobody is left on it, mail goes to the `club_contact` address in the config.

**Q31.** If a member with a guest signs up when only one place is left, should both wait together, or can the member take the place and the guest wait?

**A.** They wait together. A member and their guest are one booking, and the guest never holds a place or waits on their own.

**Q32.** If a member and guest are first on the waiting list and only one place frees up, should it go to the next person who fits, or be held until there are two?

**A.** It goes to the next person behind them who needs only one place, and the pair stays first in line. An empty seat is worse than a skipped turn.

**Q33.** Can a member add, change or remove their guest after signing up, and if adding one when the trip is full, what should happen to the member's own place?

**A.** Adding a guest later is just a second `POST /trips/{id}/signup` with `guest_name`. If the trip is full it's refused with a plain message and their own booking stays exactly as it was, because a guest never waits alone. Changing or removing a guest I haven't thought about. Your call.

**Q34.** In the last 24 hours, if a place is free while others are still waiting, can someone not on the list sign up and take it straight away, or must they join the list and be emailed like everyone else?

**A.** I haven't thought about that. Your call.

**Q35.** Should the empty-place email still go to the contacts if people are on the waiting list but none has accepted, and is once per trip enough?

**A.** Yes, it still goes even if people are waiting, because the offer can sit there unanswered and the seat would go empty. Once per trip is enough.

**Q36.** In the guest rules, should members with a place see guests in the `going` list (as first name and initial), and do organisers need a phone number for each guest?

**A.** I haven't thought about either of those. Your call.

# The plan a developer sent the client, and what the client said

**1.** Adding a guest, or anything else, is refused if there isn't room. If a trip is full, adding a guest to an existing booking gives a plain message and the member's own place or queue position stays as it was. A waiting member can add a guest and keeps their position in the queue.

**Client:** A plain sign-up on a full trip isn't refused. It joins the waiting list and is told its position.

**2.** A member can change their guest's name by signing up again with a new name, and can remove the guest by sending an empty guest name. Removing a guest from a booking with places frees one place, which is passed on in the usual way. Signing up again without mentioning a guest changes nothing.

**Client:** Fine.

**3.** Dropping out removes the member and their guest together. A guest can't stay on without the member.

**Client:** Fine.

**4.** In the last 24 hours, if a place is free and someone waiting could use it, a new sign-up doesn't jump the queue. They join the waiting list and are told they can accept the place, the same as everyone else. If nobody waiting can use it, the new person gets it straight away.

**Client:** Fine.

**5.** In the last 24 hours, everyone waiting whose booking fits the free places is emailed, and the first to accept gets them. A member with a guest needs two free places. Accepting when the places have already gone is refused with a plain message, and the person stays on the waiting list.

**Client:** In the last 24 hours everyone waiting gets the email, not just the ones whose booking fits. Someone who hears an hour before may never act, so the more people who see it, the less chance the seat goes empty.

**6.** Outside the last 24 hours, free places go automatically down the waiting list in order. A pair that doesn't fit is skipped but stays first in line.

**Client:** Fine.

**7.** Anyone still waiting when a trip enters the last 24 hours, with a place already free that they could use, is emailed the offer to accept it.

**Client:** Fine.

**8.** When an organiser signs up a member for a full trip, the member joins the waiting list like anyone else. Organisers can't push a trip over its limit; they can raise the number of places first if they want to.

**Client:** Fine.

**9.** An organiser can add, change or remove a member's guest for them, under the same rules as the member. An organiser can also accept a last-day place for a member who phones.

**Client:** Fine.

**10.** Members get a confirmation email when they sign up, join the waiting list, change their guest or drop out.

**Client:** Fine.

**11.** If the start time or title of a trip changes, everyone going or waiting is emailed. Changing only the number of places or the contacts sends nothing, except to people who get a place or an offer as a result.

**Client:** Fine.

**12.** If the start time changes, the reminder is sent again for the new time, even if one already went out. If the new reminder time has already passed, it goes at once. The last-24-hours rule and the empty-place email also follow the new time.

**Client:** Fine.

**13.** If a member drops out, or removes a guest, in the last 24 hours before a trip, the trip's contacts are emailed. Earlier drop-outs send the organisers nothing.

**Client:** Fine.

**14.** The empty-place email goes to the trip's contacts 6 hours before the start if any place is free, even if people are waiting. It is sent once per trip. If a trip is set up less than 6 hours ahead with places free, it goes at once.

**Client:** Fine.

**15.** A place that only becomes free after the 6-hour point, when no empty-place email has been sent for that trip, triggers that email then.

**Client:** Fine.

**16.** The reminder goes at 09:00 club time two days before the trip, only to members with a place, and names their guest if they have one. Anyone who gets a place after that time is sent it at once. Nobody gets it twice for the same start time.

**Client:** Fine.

**17.** Guests have no email address, so all messages about a booking go to the member.

**Client:** Fine.

**18.** Members with a place see the others going, including guests, as first name and initial, such as "Mary O.". Members on the waiting list or not signed up see only the number of places taken.

**Client:** Fine.

**19.** Organisers see each guest by full name in the going and waiting lists, shown with the member who brought them. No phone number is asked for guests.

**Client:** Fine.

**20.** Members can see their own booking on a trip: going or waiting, their position in the queue and their guest's name.

**Client:** Their state can also be offered, not just going or waiting. Put it in `me` as `{"status": "going" | "waiting" | "offered" | "none"}`, with `position` when they're waiting.

**21.** There is no limit on how many upcoming trips a member can be on, and overlapping or same-day trips are allowed without a warning.

**Client:** Fine.

**22.** Organisers can sign up for trips like any member, with the same rules and no priority.

**Client:** Fine.

**23.** Nobody can sign up, drop out, accept or add a guest once a trip has started, including an organiser acting for them.

**Client:** Fine.

**24.** Nothing can be changed on a trip that has started or been cancelled.

**Client:** Fine.

**25.** Cancelling a trip emails everyone going or waiting, stops its reminder and empty-place emails, and can't be undone. The cancelled trip stays in the list marked as cancelled.

**Client:** Fine.

**26.** The trip list shows upcoming trips, soonest first. Past trips, including past cancelled ones, appear only if asked for.

**Client:** Fine.

**27.** A trip needs a title, a start time in the future and a whole number of places of at least 1. Anything else is refused with a message saying what is wrong.

**Client:** Fine.

**28.** A trip has only a title, start time, places and contacts. There is no description, meeting point, difficulty or cost.

**Client:** Fine.

**29.** If the number of places is cut below the number going, nobody is removed. No one moves up or signs up until there is room again.

**Client:** Fine.

**30.** A trip's contacts can only be current organisers. A removed organiser drops off every list, and if a list is empty the mail goes to the club contact address.

**Client:** Fine.

**31.** If no club contact address is set, the first organiser's email is used.

**Client:** Fine.

**32.** Signing up again when already on a trip, with nothing new, just tells you your current status and sends no email. Dropping out of a trip you aren't on is refused.

**Client:** Dropping out of a trip you aren't on shouldn't be refused. It should succeed and just give your current state, because they click twice and an error makes them phone.

**33.** If you drop out and sign up again, you go to the back of the queue.

**Client:** Fine.

**34.** Removing a member logs them out at once, stops their login links working, and drops them and their guest from future trips. Their places are passed on in the usual way. They are emailed once to say they've been removed.

**Client:** Don't email the removed member. The rest is right.

**35.** Past trips still show removed members' names and phone numbers to organisers.

**Client:** Fine.

**36.** Adding a removed member's email again switches their old record back on, with the new name and phone, and keeps their history. Their old bookings and logins don't come back.

**Client:** Fine.

**37.** Adding an email that already belongs to a current member is refused. Capital letters make no difference to email addresses.

**Client:** Fine.

**38.** The last remaining organiser can't be removed, so the club is never locked out.

**Client:** Fine.

**39.** Members are added one at a time by an organiser. There is no bulk import for your existing 200.

**Client:** Fine.

**40.** A new member needs a name, email and phone number. No welcome email is sent; they ask for a login link when they want to get in.

**Client:** Fine.

**41.** Members can't edit their details or make someone an organiser. There is no way yet to change a member's details or role, short of removing and re-adding them, which also drops their upcoming bookings.

**Client:** Fine.

**42.** The first organiser is created from the email address set when the service is started, with a placeholder name and no phone number.

**Client:** Fine.

**43.** Asking for a login link with an unknown or removed email gets the same reply as a known one and sends nothing, so nobody can use it to find out who is a member.

**Client:** Fine.

**44.** A login link works for 7 days and can be used more than once. Each login lasts 90 days, and there is no log-out button.

**Client:** Fine.

**45.** Members can only act for themselves. Adding or removing members and creating, changing or cancelling trips is for organisers only, and anyone else is refused.

**Client:** Fine.

**46.** Email times are shown in club time (Europe/London unless set otherwise), with the date and a 24-hour time.

**Client:** Fine.

**47.** Settings (timezone, late window 24 hours, reminder 2 days before at 9, empty-place alert 6 hours, club contact) live in a config.json file in the data folder. Missing settings take these defaults, and changes apply after a restart.

**Client:** Fine.

**48.** If the service was switched off when an email was due, it sends it on restarting, provided the trip hasn't started. Nothing already sent is sent again.

**Client:** Fine.

**49.** All members, trips and bookings are kept when the service restarts. It runs with `python3 server.py` and writes emails as files rather than really sending them.

**Client:** Fine.
