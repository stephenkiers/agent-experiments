# Questions put to the client, and the client's answers

**Q1.** When a place comes free (someone drops out, or an organiser adds places), should the first person on the waiting list get it automatically and be told by email, or be offered it and have to accept? If offered, how long do they have before it passes to the next person?

**A.** It goes automatically to the first person waiting, and they get an email. That's fair and it's no work for the organiser. It works the same when an organiser adds places: people move up by the normal rules, with mail.

**Q2.** Is there a point before a trip (for example the night before) when places should stop being filled automatically from the waiting list, because people may not see the email in time? If so, what should happen to a place freed after that?

**A.** Yes, the last 24 hours. A place freed then isn't given automatically. Everyone waiting is emailed and the first to accept gets it, with `POST /trips/{id}/accept`. Someone moved up an hour before may never see it, and then the seat goes empty.

**Q3.** Until when can members sign up, and until when can they drop out themselves: right up to the start, or is there an earlier cut-off? If someone tries to drop out late, should it be refused, sent to an organiser, or allowed with the organisers being told?

**A.** Right up to the start, for both. There's no earlier cut-off. Once the trip has started, dropping out is refused with a plain message saying it has started, and they still show as going.

**Q4.** If an organiser reduces the places below the number already going, should we refuse the change, keep everyone and just let no one new in, or move the latest sign-ups to the waiting list? If people are moved, do they go to the front of it, ahead of those already waiting?

**A.** Keep everyone. The trip is over-full and takes no more sign-ups, and the organiser sorts it out. Nobody is moved to the waiting list. The tool doesn't throw anyone off a trip by itself.

**Q5.** How long before a trip should the reminder go out, is one enough, and should the timing ever differ from trip to trip? Should it go only to people with a place, or also to those still waiting (for example to say they don't have a place)?

**A.** One reminder, 2 days before at 09:00 club time, only to people with a place, and it says how to drop out. Two days leaves time to fill a freed place before the 24-hour rule starts. It's the same for every trip, set in the config as `reminder_days` and `reminder_hour`.

**Q6.** When a trip's date or time changes, should everyone going and waiting be emailed, and do people keep their places without having to confirm again?

**A.** I haven't thought about that. Your call.

**Q7.** When a trip is cancelled, should both those going and those waiting be emailed, and should it stay in the trip list marked as cancelled or disappear? Is cancelling final, or can a trip be reinstated, and if so do people get their places back?

**A.** Yes, everyone going or waiting gets an email. It stays in the list marked cancelled, `cancelled: true`, because a trip that vanishes makes people phone. I haven't thought about reinstating. Your call.

**Q8.** When an organiser removes a member from the club, should they lose their places on all upcoming trips, with each freed place going to the next person waiting?

**A.** Yes. They're switched off, not deleted. Their places on future trips are freed and passed on to the people waiting.

**Q9.** Can ordinary members see who else is going on a trip, or only the number of places taken? Should phone numbers always be for organisers only, and should emails never contain other members' names or numbers?

**A.** A member with a place sees the others going as first name and initial, like `{"name": "Mary O."}` in the `going` list. A member without a place sees only how many are going. Phone numbers and full names are for organisers only. I haven't thought about what goes in emails. Your call.

**Q10.** Can any organiser see, change or cancel every trip and see everyone's phone number, or only for trips they set up themselves?

**A.** Any organiser can do anything on any trip.

**Q11.** Should organisers be able to sign a member up for a trip or take them off on their behalf, for example for someone who phones in?

**A.** Yes, some members phone. The organiser passes `member_id` in the sign-up or drop-out, and the member is emailed.

**Q12.** Do organisers also go on trips as participants, signing up and taking a place like any other member, or are they counted outside the places?

**A.** I haven't thought about that. Your call.

**Q13.** Can a member bring a guest or family member who isn't in the club, or does each sign-up always count as exactly one member and one place?

**A.** One guest per trip, named, sent as `guest_name`. The guest takes a place, so that booking counts as two. More than one guest would crowd members out.

**Q14.** When a member is removed, should their name, email and phone be erased completely, or kept on the records of past trips? More generally, how long should past trips' attendee details be kept, and should organisers still see phone numbers after a trip has finished or been cancelled?

**A.** Kept. A removed member is switched off, not deleted, and past trips still show them because the club wants its trip history. I haven't thought about how long to keep things or about phone numbers after a trip. Your call.

**Q15.** Should a removed member be logged out immediately, have any unused login links cancelled, and be told by email? Can the same email address be added again later?

**A.** They're switched off and can't log in. They get no email. I haven't thought about adding the same address again. Your call.

**Q16.** If someone asks for a login link with an email address that isn't a member's, should we show the same 'check your email' response and send nothing, so outsiders can't find out who is a member?

**A.** Yes, the exact same reply, and nothing is sent. Otherwise anyone can find out who's in the club.

**Q17.** How long should a login link work for (for example 15 to 30 minutes), should it work only once, and should asking for a new link cancel the earlier one? Should we limit how many can be requested for one address (for example 5 per hour), so nobody can flood a member's inbox?

**A.** Seven days, and it can be used more than once. Members open mail days late and click twice, and nothing here is worth stealing. No more than 3 links per address per hour. I haven't thought about whether a new link cancels the old one. Your call.

**Q18.** How long should someone stay logged in before needing a new link (for example 30 days), and should it be shorter for organisers? Do you want 'log out' and 'log out everywhere' options, for example for a lost phone or shared computer?

**A.** 90 days. I haven't thought about organisers or log-out options. Your call.

**Q19.** Who may make someone an organiser or take that access away while they stay in the club, including the first organiser stepping down? Can organisers remove each other or themselves, and should we block removing the last one so the club can't be locked out?

**A.** I haven't thought about that. Your call.

**Q20.** Should members get a confirmation email for things they do themselves (signing up, joining the waiting list, dropping out), or only when something changes without them acting? Should people waiting be emailed each time they move up, or only when they get a place?

**A.** People waiting get an email when they get a place. I haven't thought about confirmations for things members do themselves. Your call.

**Q21.** If a trip is moved to a new date or time after the reminder has already gone out, should a fresh reminder be sent for the new one?

**A.** I haven't thought about that. Your call.

**Q22.** If someone gets a place after the normal reminder time has passed, should they get a reminder straight away, or is the email confirming their place enough? Likewise, should a reminder be sent late or skipped if a trip is created or moved to start sooner than the reminder period, or if the server was down when it was due?

**A.** Send them the reminder straight away, once. If the server was down when it was due, it's still sent, exactly once. I haven't thought about trips created or moved to start sooner than that. Your call.

**Q23.** Should members see their own status on each trip (going, or waiting and at what position) when they look at the trips?

**A.** Yes. Put it in `me`, with `status` as going, waiting, offered or none, and their `position` when waiting. They aren't shown how long the waiting list is or who's on it.

**Q24.** If someone drops out and then signs up again, should they go to the back of the waiting list like anyone new?

**A.** Yes, to the back.

**Q25.** Can members change their own name, phone or email, or must an organiser do it? If an email address changes, should we notify the old address, since whoever controls the email can log in as that person?

**A.** I haven't thought about that. Your call.

**Q26.** Does a trip need more information than title, start time and number of places, such as meeting point, description, what to bring, difficulty, end time or leader, and should it appear in the emails? Do you expect to store more about members later, such as emergency contacts, medical notes or membership expiry?

**A.** I haven't thought about that. Your call.

**Q27.** Is a phone number required for every member, and do members know and agree that organisers can see it? Are any members under 18, or in need of having their details hidden even from some organisers?

**A.** I haven't thought about that. Your call.

**Q28.** Which time zone should trip times in emails be shown in (for example UK time, adjusted for summer time), and do you ever run trips abroad where local time would differ?

**A.** The club's own time zone, set once as `timezone` in the config, `Europe/London` if it isn't set. Everything sent and shown uses it, abroad or not, because 9:00 must mean 9:00.

**Q29.** Should anyone be emailed when only a trip's title or number of places changes, if it doesn't affect their own place?

**A.** I haven't thought about that. Your call.

**Q30.** Should organisers be emailed about anything, such as sign-ups, late drop-outs or a trip with free places shortly before it starts, or will they just check the list?

**A.** If a place is still empty a set number of hours before the start, the organisers are emailed. That's `empty_place_alert_hours`, 6 unless changed. I haven't thought about the rest. Your call.

**Q31.** After a trip has started, should it be locked so nobody can change it, cancel it, sign up or drop out? Should past trips still appear in the trip list, and for members, organisers or both?

**A.** Nobody can sign up or drop out once it's started. I haven't thought about changing or cancelling after that. Past trips are left out of the list unless asked for.

**Q32.** Can a member be signed up for two trips on the same day, or should we stop or warn them? Should there be any limit on how many trips someone can be signed up for at once?

**A.** I haven't thought about that. Your call.

**Q33.** Do you have an existing member list, such as a spreadsheet, that needs loading in at the start or regularly from another system?

**A.** I haven't thought about that. Your call.

**Q34.** Should a new member get a welcome email when an organiser adds them, so they know they can log in, or nothing until they first ask for a login link?

**A.** I haven't thought about that. Your call.

**Q35.** Do you need a history of who did what and when (sign-ups, drop-outs, organiser changes), for example to settle disputes about places, and who should see it? Should organisers still see that someone who dropped out had been signed up?

**A.** Yes, for things an organiser does for someone else or to a trip: who, what and when. Organisers can read it at `GET /log`. When a member says "I never dropped out", someone has to be able to check. I haven't thought about the rest. Your call.

**Q36.** Who will look after the service day to day, and are they comfortable changing a settings file? Who will have access to the computer it runs on and its backups, and how much recent data could you tolerate losing if the machine failed?

**A.** I haven't thought about who looks after it or has access. Your call. As for losing data: a sign-up that was confirmed must survive the server being killed.

**Q37.** Should members be able to ask through the service for a copy of their data or its deletion, or will an organiser handle that by hand? May we delete the stored copies of sent emails, which include login links and personal details, and after how long?

**A.** I haven't thought about that. Your call.

**Q38.** Will places always be first come, first served, or might you later give some members priority (for example new members or people who missed out last time), or make a place depend on a payment or deposit?

**A.** First come, first served. Money and deposits are the trip organiser's business, not the tool's.

**Q39.** Who will want to change the wording of the emails, and is editing a text file acceptable? Should members be able to turn some emails off, and might you later want to send messages by text or WhatsApp as well?

**A.** The secretary will want to reword them. A text file per kind of mail under `templates/` is fine. I haven't thought about turning emails off or about texts. Your call.

**Q40.** Do you expect to run repeating trips, such as the same walk every month, or is each trip always set up on its own?

**A.** I haven't thought about that. Your call.

**Q41.** When an organiser signs up someone who phones in and the trip is full or has people waiting, must that person join the back of the waiting list like anyone else, or may the organiser put them straight on the trip, over the limit or ahead of the others?

**A.** They join the back of the waiting list like anyone else. First come, first served, even when an organiser does it for them.

**Q42.** If one place comes free and the first booking waiting is a member with a guest (needing two), should the place go to the next person waiting who needs only one, or be held until two are free?

**A.** The single gets the place, and the pair stays first in line until two places are free. An empty seat is worse than a skipped turn.

**Q43.** If a member signs up with a guest and only one place is left, should the two of them go on the waiting list together, should the member get the place while the guest waits, or should the booking be refused?

**A.** They go on the waiting list together as one booking. A guest never waits alone, and never holds a place alone either.

**Q44.** In the last 24 hours, if a free place has been offered to everyone waiting and nobody has accepted yet, can a member who wasn't on the waiting list sign up and take it straight away, or must they join the list and accept like the others?

**A.** I haven't thought about that. Your call.

**Q45.** If an organiser adds places in the last 24 hours, should those also be offered to everyone waiting with the first to accept getting them, or be filled automatically in waiting-list order?

**A.** Same as any freed place: people move up by the normal rules. Inside the last 24 hours that means everyone waiting is emailed and the first to accept gets it.

**Q46.** Can a member add, change or drop just their guest after signing up, without losing their own place or their spot on the waiting list? If they add a guest when the trip is full, should it be refused, or should the guest wait while the member keeps their place?

**A.** Adding a guest later is a second `POST /trips/{id}/signup` with `guest_name`. If the trip is full, it's refused with a plain message and their booking stays as it was, because a guest never waits alone. I haven't thought about changing or dropping just the guest. Your call.

**Q47.** Do any members have no email address, or share one with a partner? If so, how should they be added, given that login and all messages go by email?

**A.** Every member has their own address, so a second member with the same address is refused. Addresses are compared ignoring case and spaces. I haven't thought about members with no email at all. Your call.

**Q48.** Who should see a guest's name: organisers only, or also the other members going? If members see guests, should it be as first name and initial ("Tom B.") or just as "Mary O. + guest", given that the guest hasn't agreed to be listed?

**A.** Organisers see the guest's name, as `guest_name` on the entry in their `going` and `waiting` lists. I haven't thought about whether other members see guests. Your call.

**Q49.** Should the link in reminder and 'a place is free' emails log the person straight in, which is easier but means anyone the email is forwarded to can act as them, or should it just point to the site, where they log in as usual?

**A.** I haven't thought about that. Your call.

**Q50.** If someone waiting phones in to say yes to a place offered in the last 24 hours, can an organiser accept it for them, as with sign-ups and drop-outs?

**A.** I haven't thought about that. Your call.

**Q51.** When a place is still empty 6 hours before the start, should all organisers be emailed or only the one who set the trip up, and should the email still go out if the place is already on offer to people waiting? If a full trip loses someone after the 6-hour point, should organisers be alerted straight away?

**A.** It goes to the trip's contacts. Those start as the organiser who made the trip and can be changed. It still goes out even if the place is on offer, because the offer stays open until the start and the seat is still empty. I haven't thought about a drop-out after the 6-hour point. Your call.

**Q52.** When a trip starts, should people still on the waiting list get an email saying they didn't get a place, so nobody turns up hoping, or is hearing nothing fine?

**A.** I haven't thought about that. Your call.

**Q53.** When a place offered in the last 24 hours has been taken, should the others who were offered it get an email saying it has gone, or only be told if they try to accept?

**A.** Yes. As soon as the place is taken, everyone else who was offered it gets an email saying it has gone.

**Q54.** If you change a club-wide setting such as the reminder days or the empty-place alert hours, should it also apply to trips already set up whose emails have not gone out yet, or only to trips created afterwards?

**A.** I haven't thought about that. Your call.

**Q55.** If the secretary breaks an email template (for example deletes it or mistypes a placeholder), should we send the email with the standard wording and note the problem for organisers, or hold it until the template is fixed?

**A.** I haven't thought about that. Your call.
