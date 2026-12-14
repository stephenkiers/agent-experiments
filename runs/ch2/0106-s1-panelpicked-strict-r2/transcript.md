# Questions put to the client, and the client's answers

**Q1.** When a place frees up on a full trip, should the first person waiting be moved to going automatically (and emailed), or be offered the place and have to accept within a time limit (and if so, how long)?

**A.** Move them to going automatically and email them. It's fair, and it's no work for the organiser.

**Q2.** Is there a cut-off after which members can no longer sign up or drop out (for example some hours before the trip, or once it has started), can organisers override it, and what happens to late drop-outs and vacated places?

**A.** Members can sign up or drop out right up to the start. Once the trip has started, both are refused with a plain message saying the trip has started, and anyone already going is still shown as going. Money and reservations are the organiser's business, not the tool's. I haven't thought about organisers overriding that, so that's your call. A place freed in the last 24 hours isn't handed out automatically: everyone waiting is emailed, and the first to accept with `POST /trips/{id}/accept` gets it.

**Q3.** If a place frees up very late, such as the night before or an hour before the trip, should the waiting person still be moved up automatically, or is there a cut-off after which nobody is promoted because they may not see the email or be able to come?

**A.** In the last 24 hours nobody is moved up automatically. Everyone waiting is emailed and the first to accept gets it, through `POST /trips/{id}/accept`. Someone moved up an hour before may never see the email, and then the seat goes empty.

**Q4.** What do members need to know about a trip beyond title, time and places, such as meeting point, distance, difficulty, cost or what to bring?

**A.** I haven't thought about that. Your call.

**Q5.** Do organisers need to add or remove a particular member on a trip on their behalf (for example someone who phones to drop out or can't use the website), or reorder the waiting list?

**A.** Yes, an organiser can sign a member up or drop them out on their behalf, by passing `member_id`, and the member gets an email. Some members phone. I haven't thought about reordering the waiting list. Your call.

**Q6.** Do members need to bring guests or sign up someone else, so that one sign-up can take more than one place, or is it strictly one place per member?

**A.** A member can bring one guest per trip. The guest is named in `guest_name` and takes a place, so that booking counts as two. Partners come along, and more than one guest would crowd members out.

**Q7.** Do any members, such as couples or families, share an email address but need to sign up separately, or should each email be unique (ignoring upper and lower case), with re-adding an existing address refused?

**A.** Every member has their own address. Compare addresses ignoring case and spaces, and refuse a second member with the same address.

**Q8.** If an organiser reduces the places below the number already going, should the change be refused, should the latest sign-ups be moved to the front of the waiting list, or should everyone keep their place with the trip over-full?

**A.** Everyone keeps their place and the trip is over-full. It takes no more sign-ups, and the organiser sorts it out. The tool doesn't throw anyone off a trip by itself.

**Q9.** When an organiser increases the places, should people on the waiting list be moved up automatically, in queue order, and emailed?

**A.** Yes, they move up by the normal rules and get an email.

**Q10.** Which events should email people (your own sign-up, drop-out or joining the waiting list, promotion, changes to title, date or places, cancellation, removal from the club), and do people on the waiting list get trip change emails too?

**A.** Anyone who gets a place off the waiting list must be emailed. That's the one that matters most. Ask me about specifics.

**Q11.** How long before a trip should the reminder be sent (for example 24 or 48 hours), and should it go only to those with a place or also to those waiting?

**A.** One reminder, two days before, at 09:00 club time, only to people with a place. It should say how to drop out. Two days leaves time to fill a freed place before the 24-hour rule starts. Keep the days and hour in the config as `reminder_days` and `reminder_hour`.

**Q12.** If a trip's date or time is moved, should everyone going and waiting keep their places and be told, and should a new reminder be sent for the new time even if one has already gone out?

**A.** I haven't thought about that. Your call.

**Q13.** If someone signs up or is promoted from the waiting list after the reminder time has passed, should they get a reminder straight away?

**A.** Yes, send it to them straight away, once.

**Q14.** Should ordinary members see the names of who else is going or waiting (never phone numbers), or only the counts?

**A.** A member who has a place sees the others going as first name and initial, like "Mary O.", in the `going` list. A member without a place sees only how many are going. Full names and phone numbers are for organisers only, because phone numbers mustn't get around.

**Q15.** Should members be able to see their own status on each trip (going, or waiting and at what position)?

**A.** Yes. A member reading a trip sees their own state under `me`: going, waiting with their position, offered, or none. They aren't shown how long the waiting list is or who's on it.

**Q16.** If someone drops out and then signs up again, even after dropping out by mistake, do they join the back of the waiting list, or can they get their old place or position back?

**A.** They go to the back.

**Q17.** Are organisers, including the trip leader, also members who sign up for trips and take up places like anyone else?

**A.** I haven't thought about that. Your call.

**Q18.** When a member is removed from the club, should they be dropped from all upcoming trips (promoting people who are waiting), be logged out immediately, and be emailed about it?

**A.** Switch them off rather than delete them. They can't log in, and their places on future trips are freed and passed on to people waiting by the normal rules. They don't get an email.

**Q19.** After a member leaves, should past trip records still show them, and do you have any rule about deleting phone numbers or other personal details (for example when someone leaves or after a trip)?

**A.** Yes, past trips still show them, because the club wants its trip history. I haven't thought about deleting phone numbers or other details. Your call.

**Q20.** If someone asks for a login link with an unrecognised email, is it acceptable to show the usual reply and send nothing so nobody can find out who is a member, and may people ever register themselves?

**A.** Yes, the same reply and no mail, otherwise anyone can find out who's in the club. Nobody registers themselves: only organisers add members, with `POST /members`.

**Q21.** How long should an emailed login link stay valid, and should it work only once, bearing in mind that some mail scanners open links and some members may open or click the email later or twice?

**A.** Seven days, and it can be used more than once. Members open mail days late and click twice, and nothing here is worth stealing.

**Q22.** How long should a member stay logged in before needing a new link: days, months, or until they log out?

**A.** 90 days.

**Q23.** Should past and cancelled trips still appear in the trip list, clearly marked with their status, or only upcoming ones?

**A.** Past trips are left out unless someone asks for them, with the soonest trip first. A cancelled trip stays in the list marked `cancelled: true`, because a trip that vanishes makes people phone.

**Q24.** Is cancelling a trip final, or might an organiser need to reinstate one cancelled by mistake with the same sign-ups?

**A.** I haven't thought about that. Your call.

**Q25.** Should organisers be emailed about anything, such as a drop-out or a promotion from the waiting list shortly before a trip?

**A.** I haven't thought about that. Your call.

**Q26.** Which time zone and date format should emails use for trip dates and times (for example UK local time, given the server works in UTC)?

**A.** Use the club's own time zone, set once in the config as `timezone` (Europe/London if it isn't set), in everything sent and shown. Write times as 24-hour HH:MM. Everyone is in one place, so "9:00" must mean 9:00.

**Q27.** Is there any limit on how many trips or waiting lists one person can be on, and may they sign up for trips that overlap in time?

**A.** I haven't thought about that. Your call.

**Q28.** What should stop the last remaining organiser (including the first one set up) from being removed or demoted, even by themselves, and locking the club out?

**A.** I haven't thought about that. Your call.

**Q29.** Do you need to edit a member's name, email, phone or organiser role after they are added, or is removing and re-adding them enough?

**A.** I haven't thought about that. Your call.

**Q30.** Do you have an existing member list to import in bulk, or will organisers add all 200 people one at a time?

**A.** I haven't thought about that. Your call.

**Q31.** Should members be emailed when a new trip is created, given that this could mean 200 emails each time?

**A.** I haven't thought about that. Your call.

**Q32.** Do organisers need a record of no-shows, late drop-outs or payments, now or within the next six months?

**A.** I haven't thought about that. Your call.

**Q33.** Which member details are required, and may the phone number be left empty?

**A.** I haven't thought about that. Your call.

**Q34.** If a removed member later rejoins with the same email, should their old history be restored or should they be treated as brand new?

**A.** I haven't thought about that. Your call.

**Q35.** Should a trip require a start time in the future and at least one place, with nonsensical values refused?

**A.** I haven't thought about that. Your call.

**Q36.** If a member signs up twice, or drops out of a trip they are not on, should that be quietly accepted and show their current status, or be refused as an error?

**A.** Quietly accept it and return their current state with a 200. If they're waiting, that includes their position. They click twice, and an error makes them phone.

**Q37.** If a member with a guest is first on the waiting list and only one place frees up, should they keep their position while the next person who fits gets it, should the place be held until two are free, or should the member be offered it to come without the guest?

**A.** They keep their place at the front, and the next person behind who needs just one place gets it. An empty seat is worse than a skipped turn.

**Q38.** If a member wants to bring a guest but only one place is left, should both go on the waiting list, or should the member get the place and the guest wait?

**A.** Both go on the waiting list together. A member and their guest are one booking, and the guest never holds a place or waits on their own.

**Q39.** Can a member who is already going or waiting add, rename or remove a guest later without losing their own place or queue position, and if the trip is full when they add one, what happens to the guest?

**A.** If they try to add a guest and the trip is full, it's refused with a plain message and their booking stays as it was, because a guest never waits on their own. Adding a guest later is just a second `POST /trips/{id}/signup` with `guest_name`. I haven't thought about renaming or removing a guest. Your call.

**Q40.** In the last 24 hours, while a freed place is being offered to the waiting list, can someone who isn't on the list sign up and take it, or is it reserved for those already waiting (and if so, until when)?

**A.** I haven't thought about that. Your call.

**Q41.** When an organiser signs a member up for a full trip, should the member join the waiting list like anyone else, or can the organiser put them straight onto the trip, over the limit or ahead of the queue?

**A.** They join the waiting list like anyone else. The organiser is only doing it on their behalf.

**Q42.** When a trip is cancelled or its date or time changes, should both those going and those waiting be emailed?

**A.** For a cancellation, yes: everyone going or waiting gets an email, and the trip stays in the list marked `cancelled: true`. I haven't thought about date or time changes. Your call.

**Q43.** Can a member who wants to stay on the trip but whose guest can't come be offered a simple way to drop only the guest right up to the start, with the freed place passed on as usual?

**A.** I haven't thought about that. Your call.

**Q44.** Should members get a confirmation email for things they do themselves (signing up with a place, joining the waiting list, dropping out), or only for changes made by someone or something else?

**A.** I haven't thought about that. Your call.

**Q45.** Should other members with a place see that someone is bringing a guest, and if so how (just "+1", or the guest's name shortened like members' names), or is that for organisers only?

**A.** I haven't thought about that. Your call.

**Q46.** Emails are only written to a folder here, so what will actually send them, and does it delete or move each file once sent?

**A.** How mail goes out should be swappable by a setting, because the club will move to a mail service later. `MAIL_SENDER` names a Python module with `send(message)`, and the default just writes to the outbox. I haven't thought about deleting or moving the files. Your call.

**Q47.** Which computer and operating system will run this, and which Python 3 version is on it? This decides which standard library features can be used, including time zone support, which Windows lacks out of the box.

**A.** That's up to you.

**Q48.** Emails need to tell people how to drop out or accept a place before any screens exist, so what web address should those links use (for example https://club.example/trips/<id>)?

**A.** I haven't thought about that. Your call.

**Q49.** If the server is down when a reminder or other timed email is due, should it be sent late once the server is back, as long as the trip hasn't started?

**A.** Each reminder is sent exactly once, even across a restart or the clock jumping past the reminder time.

**Q50.** If a member is confused or can't make a change (for example the trip has already started), whom should the message or email tell them to contact, and at what address or number?

**A.** They should reply to the email, and the reply goes to the trip's contacts by name. That's the `reply_to` list, falling back to `club_contact` in the config if a trip has no contacts left. I haven't thought about giving a phone number. Your call.

**Q51.** If only the title or number of places changes, should anyone who keeps the same status be emailed about it?

**A.** I haven't thought about that. Your call.
