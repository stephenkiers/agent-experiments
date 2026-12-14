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

**1.** If a new person signs up in the last 24 hours while others are waiting for a free place, they can't jump the queue: they join the waiting list, are told about the free place, and can accept it, first come first served. If nobody waiting would fit in the free places, a newcomer who fits gets one straight away.

**Client:** Fine.

**2.** In the last 24 hours, only waiting bookings that fit the free places are emailed an offer, and they are emailed again each time another place frees up. The first to accept gets it, and there is no other time limit before the trip starts.

**Client:** In the last 24 hours everyone waiting is emailed when a place frees, not only the bookings that fit. The first to accept with `POST /trips/{id}/accept` gets it.

**3.** If an organiser signs a member up for a full trip, that member joins the waiting list like anyone else. An organiser can't push a trip over its number of places.

**Client:** Fine.

**4.** An organiser can accept a free place, add a guest or drop someone out on a member's behalf, under the same rules as the member, and the member is emailed.

**Client:** Fine.

**5.** You get an email confirming your own sign-up (with a place or on the waiting list, including your position), adding, changing or removing a guest, and dropping out.

**Client:** Fine.

**6.** If a trip's start time changes, everyone going or waiting is emailed the old and new time.

**Client:** Fine.

**7.** Changing a trip's title or number of places sends no email by itself. People are only emailed if the change moves them up or gives them an offer.

**Client:** Fine.

**8.** If the start time changes, the reminder is sent again for the new time, even if one already went out. If the new reminder time has already passed, it is sent at once.

**Client:** Fine.

**9.** If someone with a place drops out or is removed in the last 24 hours before the start, the trip's contacts are emailed. The same applies when an organiser drops them out.

**Client:** Fine.

**10.** The empty-place email goes to the contacts once per trip. If the trip is full at the 6-hour mark but a place frees up later, before the start, it is sent then.

**Client:** Fine.

**11.** A guest is removed by signing up again with an empty guest_name, which frees that place for others. Signing up again with a different name just changes the guest's name.

**Client:** Fine.

**12.** Signing up again without mentioning a guest changes nothing: an existing guest stays, no new email is sent, and you are told your current status.

**Client:** Fine.

**13.** A waiting member can add or remove a guest and keeps their position in the queue. Adding a guest is refused only for someone who already has a place and there is no free place for the guest.

**Client:** Fine.

**14.** A member can't have a guest if they are not signing up themselves, and dropping out always removes both.

**Client:** Fine.

**15.** Members with a place see guests in the going list by first name and initial, just like members. Members without a place, including those waiting, see only the number of places taken.

**Client:** Fine.

**16.** Organisers see each guest's name next to the member who brought them. No phone number is collected for guests.

**Client:** Fine.

**17.** Guests count towards places taken. They get no emails of their own, so the member's emails mention them.

**Client:** Fine.

**18.** Organisers can sign up for trips as ordinary participants, with the same rules and the same place in the queue as anyone else.

**Client:** Fine.

**19.** A member can be on trips that overlap or fall on the same day, with no warning, and there is no limit on how many upcoming trips they can be on.

**Client:** Fine.

**20.** A trip has only a title, a start time and a number of places. There is no description, meeting point, difficulty or cost.

**Client:** Fine.

**21.** There is no bulk import: organisers add the 200 existing members one at a time.

**Client:** Fine.

**22.** Adding someone with the email of a removed member switches the old record back on, with the new name, phone and organiser setting. Their old trip places are not restored.

**Client:** Fine.

**23.** Adding an email that already belongs to an active member is refused. This also means there is no way to change a member's details or make them an organiser, short of removing and re-adding them, which loses their upcoming places.

**Client:** Fine.

**24.** Email addresses are treated the same whether typed in capitals or not.

**Client:** Fine.

**25.** Adding a member needs a valid email and a name; the phone number is optional.

**Client:** Fine.

**26.** A newly added member is sent a short welcome email telling them they can ask for a login link.

**Client:** Fine.

**27.** The first organiser starts with their email address as their name and no phone number.

**Client:** Fine.

**28.** The last remaining organiser can't be removed.

**Client:** Fine.

**29.** A removed member is sent no email. Their login links and current logins stop working at once, and they are taken off every trip's contact list and every upcoming waiting list.

**Client:** Fine.

**30.** Asking for a login link with an unknown or removed email gets the same reply as a real one, but no email is sent, so nobody can find out who is a member.

**Client:** Fine.

**31.** Asking for a new login link leaves earlier links working until their own seven days are up. There is no limit on how often one can be asked for.

**Client:** There has to be a limit. At most 3 login links per email address per hour, and that counts addresses that aren't members too. After that no mail is sent, but the reply looks the same. It stops someone filling a member's inbox.

**32.** A new trip needs a title, a start time in the future and at least one place. Anything else is refused.

**Client:** Fine.

**33.** A trip can't be changed or cancelled once it has started. An organiser also can't move a start time into the past.

**Client:** Fine.

**34.** A cancelled trip can't be reopened or changed, and nobody can sign up, drop out or accept on it. No reminders or other alerts are sent for it.

**Client:** Fine.

**35.** Once a trip has started, nobody can drop out or accept a place, just as nobody can sign up.

**Client:** Fine.

**36.** The trip list is in order of start time. Trips that have started, cancelled ones included, are only shown if asked for by adding ?past=true.

**Client:** Fine.

**37.** Anyone logged in can see on each trip whether they are going or waiting, and their position if waiting.

**Client:** Fine.

**38.** Any organiser can manage any trip, not only the one who created it or its contacts.

**Client:** Fine.

**39.** A trip's contact list can only contain active organisers. When changing it, you give the whole new list.

**Client:** Fine.

**40.** The reminder goes at 09:00 club time two calendar days before the trip's date. If someone gets a place after that, including on a trip created at short notice, they get it at once.

**Client:** Fine.

**41.** Someone who drops out after getting a reminder and later gets a place again is not sent a second one, unless the start time has changed.

**Client:** Fine.

**42.** If the service was switched off when a reminder or alert was due, it is sent when it starts again, provided the trip hasn't started.

**Client:** Fine.

**43.** Dropping out of a trip you are not on, or accepting a place when you are not waiting or none is free for you, is refused with a plain message.

**Client:** Dropping out of a trip you're not on shouldn't be refused. It succeeds and tells you where you stand, because they click twice and an error makes them phone. Likewise, if the person who won the place accepts again, that succeeds.

**44.** Ordinary members who try to do organiser things are refused, as is anyone not logged in. Every refusal comes with a short explanation in plain English.

**Client:** Fine.

**45.** Settings go in a file called config.json in the data folder: timezone, late_window_hours (24), reminder_days (2), reminder_hour (9), empty_place_alert_hours (6) and club_contact. Changes take effect after a restart.

**Client:** The config also needs `club_name`, `guest_limit` (1), and `claim_hours` (24). Those numbers will be argued about at committee, so they shouldn't be in code.

**46.** If club_contact is not set, mail that would go to it goes to the first organiser's address set at startup.

**Client:** Fine.

**47.** The service is started with python3 server.py, with the port, data folder and first organiser's email set when it starts. Everything is kept in the data folder and survives a restart.

**Client:** Fine.
