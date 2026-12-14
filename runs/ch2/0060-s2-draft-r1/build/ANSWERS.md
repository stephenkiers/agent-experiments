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

**1.** A place is one seat. A member and their guest are one booking that takes two places, and both count in the number of places taken.

**Client:** Fine.

**2.** More than 24 hours before a trip, a freed place goes automatically to the first booking waiting that fits, and that member is emailed. A pair that doesn't fit stays first in line while a single person behind them moves up.

**Client:** Fine.

**3.** In the last 24 hours nobody is moved up automatically. When a place frees up, everyone waiting whose booking would fit is emailed, and the first to accept gets it. An acceptance with no room, or outside those 24 hours, is refused.

**Client:** In the last 24 hours everyone waiting is emailed, not only those whose booking would fit. The first to accept with `POST /trips/{id}/accept` gets it.

**4.** In the last 24 hours, someone not yet on the list can't jump ahead of waiting people who would fit. They join the list and can accept the free place like everyone else. If nobody waiting would fit, they get it straight away.

**Client:** Fine.

**5.** When an organiser signs up a member for a full trip, the member joins the waiting list like anyone else. Organisers can't push a trip over its limit by adding people.

**Client:** Fine.

**6.** Members get an email confirming each thing they do themselves: getting a place, joining the waiting list, dropping out, and adding, changing or removing a guest.

**Client:** Fine.

**7.** If a trip's start time changes, everyone going or waiting is emailed the old and new times. Changing only the title or the number of places sends no email, except to people who get a place or are offered one because of it.

**Client:** Fine.

**8.** If the start time changes, people with a place get a reminder for the new time, even if they already had one. It goes two days before at 09:00 club time, or at once if that moment has passed.

**Client:** Fine.

**9.** If a member with a place drops out or is removed from the club in the last 24 hours, the trip's contacts are emailed.

**Client:** Fine.

**10.** A member can change their guest's name by signing up again with the new name. They can remove the guest by signing up again with an empty guest name, which frees that place for others.

**Client:** Fine.

**11.** A waiting member who adds a guest keeps their spot in the queue, and the two then wait together. A member who has a place can only add a guest if there is a free place and nobody waiting is entitled to it first.

**Client:** Fine.

**12.** Members with a place see guests in the going list as first name and initial, like members. Members without a place see only the number going.

**Client:** Fine.

**13.** We don't ask for or keep phone numbers for guests. Organisers see each guest's name alongside the member who is bringing them.

**Client:** Fine.

**14.** Organisers can sign up for trips themselves, under the same rules as any member.

**Client:** Fine.

**15.** Members can be on overlapping or same-day trips, and there is no limit on how many upcoming trips one member can be on.

**Client:** Fine.

**16.** Signing up again when already on a trip, with nothing new, changes nothing and sends no email. Dropping out of a trip you aren't on is refused.

**Client:** Dropping out of a trip you aren't on shouldn't be refused. It succeeds and returns where they stand now, because they click twice and an error makes them phone.

**17.** A member who drops out takes their guest with them. If they sign up again, they go to the back of the queue.

**Client:** Fine.

**18.** Once a trip has started, signing up, accepting, dropping out, changing guests, editing and cancelling are all refused.

**Client:** Fine.

**19.** An organiser can't create a trip, or move one, to a time that has already passed. The number of places must be a whole number of at least 1.

**Client:** Fine.

**20.** If an organiser cuts places below the number going, nobody is removed. No one else gets a place until the number going is below the new limit.

**Client:** Fine.

**21.** A cancelled trip can't be reopened or edited, nobody can sign up or drop out, and no reminders or empty-place emails are sent for it.

**Client:** Fine.

**22.** Everyone with a place gets one reminder, two days before at 09:00 club time. Anyone who gets a place after that is sent it at once. People waiting and guests get no separate reminder.

**Client:** Fine.

**23.** If a place is still empty 6 hours before the start, the trip's contacts are emailed, even if people are waiting. This happens only once per trip, even if the trip is later moved.

**Client:** Fine.

**24.** A trip's contacts start as the organiser who created it and can only be changed to current organisers. If none are left, mail goes to the club contact address, or to the first organiser if no club address is set.

**Client:** Fine.

**25.** When a member is removed, they are logged out, their login links stop working, and their upcoming places and waiting spots are freed. Their name and phone stay on past trips.

**Client:** Fine.

**26.** A removed member gets one email saying they have been removed and have been taken off their upcoming trips.

**Client:** No, a removed member gets no email. Their freed places are just passed on to people waiting in the usual way.

**27.** Adding a removed member again with the same email switches their old record back on with the new details. Their earlier upcoming bookings are not restored.

**Client:** Fine.

**28.** Adding an email address that already belongs to a current member is refused. Capital letters in email addresses are ignored.

**Client:** Spaces should be ignored as well as capital letters when comparing addresses. Otherwise that's right: every member has their own address.

**29.** The last remaining organiser can't be removed, so the club is never left without one.

**Client:** Fine.

**30.** Organiser rights are chosen when a member is added. There is no separate way to promote, demote or edit a member; to change details, remove and add them again, which takes them off upcoming trips.

**Client:** Fine.

**31.** Members are added one at a time. There is no bulk import for your existing 200.

**Client:** Fine.

**32.** No welcome email is sent when a member is added. They get an email when they ask for a login link.

**Client:** Fine.

**33.** Asking for a login link with an unknown or removed email gets the same reply as a real one, but no email is sent, so nobody can check who is a member.

**Client:** Fine.

**34.** A login link works for 7 days and can be used more than once. Asking for a new one doesn't cancel older ones. Once logged in, you stay logged in for 90 days.

**Client:** Fine.

**35.** Only organisers can add or remove members, create, change or cancel trips, see phone numbers and full names, or act for another member. Anyone else is refused with a plain message.

**Client:** Fine.

**36.** The trip list shows upcoming trips, soonest first, including cancelled ones marked as cancelled. Trips that have started, cancelled or not, appear only if you ask for past trips.

**Client:** Fine.

**37.** Trips have only a title, start time and number of places. There is no description, meeting point, difficulty or cost.

**Client:** Fine.

**38.** Emails name the trip and give its date and start time in the club's time zone (Europe/London unless changed), using the 24-hour clock.

**Client:** Fine.

**39.** The time zone, reminder days and hour, the 24-hour late period, the 6-hour empty-place alert and the club contact address are set in one settings file, read when the service starts.

**Client:** The file is `DATA_DIR/config.json`, and it also holds `club_name`, `guest_limit` and `claim_hours`. The numbers will be argued about at the next committee meeting, so they all belong there.

**40.** Emails are not actually sent yet. Each one is saved as a file in an outbox folder, ready for a real mail service to be connected later.

**Client:** Make the way mail is sent swappable by a setting now: `MAIL_SENDER` names a Python module with `send(message)`, and the outbox is just the default. The club will move to a mail service later without changing the rest.

**41.** Everything is saved, so a restart loses nothing. Reminders or alerts missed while the service was off are sent when it starts again, as long as the trip hasn't started.

**Client:** Fine.
