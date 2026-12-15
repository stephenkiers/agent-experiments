# Questions put to the client, and the client's answers

**Q1.** What goes wrong today with how you run sign-ups that you most want this to fix?

**A.** An empty seat on a full trip is the worst thing. Today it's a reply-all thread and one organiser's spreadsheet, and places get lost in it. Ask me about specifics.

**Q2.** When a place frees up and people are waiting, does the first in line get it automatically (with an email), or are they offered it and have to accept within a time limit (if so, how long)? Do you expect that approach to change?

**A.** Automatically. The first person waiting gets the place and is emailed, which is fair and is no work for the organiser. In the last 24 hours it's different: everyone waiting is emailed and the first to accept gets it, because someone moved up an hour before may never see it. The 24 will be argued about, so keep it in the config as `late_window_hours`.

**Q3.** When can people sign up and drop out: is there an opening date, closing time or cut-off (and does it differ by trip), does the waiting list stop moving at some point before departure, what happens to a place freed after that, and what should someone do if they need to pull out late?

**A.** I haven't thought about opening dates or closing times, other than nobody signs up once a trip has started. The waiting list stops moving automatically 24 hours before. After that, a freed place goes to whoever accepts first out of everyone waiting. Someone pulling out late just drops out, and that frees the place.

**Q4.** How will members get into the system: can only organisers add them (one at a time or by importing your existing list), or can people register themselves? Should new members get a welcome email?

**A.** Only organisers add members, with `POST /members`. Nobody registers themselves, because the club knows its members and open sign-up invites strangers. I haven't thought about importing the list or a welcome email. Your call.

**Q5.** Do any members, such as couples or households, share an email address but need to sign up separately, bearing in mind that whoever reads that inbox could log in as either?

**A.** No. Every member has their own address. Compare addresses ignoring case and spaces, and refuse a second member with the same address.

**Q6.** Is it strictly one member, one place, or can members bring guests or book for others such as a partner, child or non-member?

**A.** A member may bring one guest per trip. The guest is named and takes a place: send `guest_name` with the sign-up. Partners come along, but more than one guest crowds members out.

**Q7.** Can organisers sign up or drop out a particular member on their behalf, for example someone who phones in?

**A.** Yes, because some members phone. The organiser's sign-up or drop-out carries `member_id`, and the member is emailed. A member can't do that for someone else.

**Q8.** If an organiser lowers the number of places below the number already going, should the change be refused, should the latest sign-ups move to the front of the waiting list (and be emailed), or should the trip stay over-full?

**A.** The trip stays over-full and nobody is removed. It takes no more sign-ups, and the organiser sorts it out. The tool doesn't throw anyone off a trip by itself.

**Q9.** Are there, or might there be, limits on who can join or how many trips they can book (experience, paid-up subscription, trips per season, number of waiting lists, overlapping trips)?

**A.** I haven't thought about that. Your call.

**Q10.** Might who gets a place ever depend on more than who asked first, for example new members, people who missed out last time, or committee priority?

**A.** No. First come, first served.

**Q11.** If someone drops out and then signs up again, do they go to the back of the queue like anyone new?

**A.** Yes, they go to the back.

**Q12.** Do trips involve money (fees, deposits, refunds), now or in future, and must this service track it or hold a place until someone pays?

**A.** I haven't thought about that. Your call.

**Q13.** What do members need to know about a trip beyond title, date and places (description, meeting point, finish time, end date, difficulty, distance, cost, car sharing, kit list), in the trip list and in reminder emails?

**A.** I haven't thought about that. Your call.

**Q14.** When a member is removed from the club, should they be taken off all upcoming trips and waiting lists (moving others up and emailing them), be logged out with unused login links cancelled, and get no further email? Should the removed person be told?

**A.** They're switched off, not deleted, so they can't log in any more. Their places on future trips are freed and passed on by the normal rules, with emails to whoever moves up. Past trips still show them. The removed person gets no email.

**Q15.** When someone leaves, should their name, email, phone and trip history be erased or kept (and for how long), and can they be re-added later with the same email?

**A.** Kept, not erased. The club wants its trip history, so past trips still show them. I haven't thought about how long to keep it or about re-adding them. Your call.

**Q16.** Should ordinary members see the names of who else is going or waiting, or only the number of places taken and their own status and queue position?

**A.** A member with a place sees who else is going as first name and initial, like "Mary O.", in a `going` list. A member without a place sees only how many are going. Waiting members see their own position in `me` and nothing about who else is waiting or how many.

**Q17.** Should every organiser see every member's phone number for every trip, including past ones, or should this be narrower, such as only that trip's leader around the trip date?

**A.** Phone numbers are for organisers only, because they must not get around. I haven't thought about narrowing it further. Your call.

**Q18.** Can every organiser manage everything, including every trip and other organisers, or should trips have their own owners or leaders, or some powers be reserved for the first organiser?

**A.** Any organiser can do anything on any trip. Each trip has a list of `contacts` chosen from the organisers, set with `PATCH /trips/{id}`, and replies go to them. It starts as the organiser who made the trip. If none are left, replies go to the club contact in the config.

**Q19.** Should the system refuse to remove or demote the last organiser, and should the first organiser be protected from removal by others?

**A.** I haven't thought about that. Your call.

**Q20.** Who can change a member's name, phone number and email after they've been added: the member, an organiser, or both?

**A.** I haven't thought about that. Your call.

**Q21.** Do organisers go on trips themselves, and if so does a leader take up one of the limited places?

**A.** I haven't thought about that. Your call.

**Q22.** How long before a trip should the reminder go out, should there be more than one, and might organisers want to change the timing per trip or for the whole club?

**A.** One reminder, 2 days before at 09:00 club time, only to people with a place, and it says how to drop out. Two days leaves time to fill a freed place before the 24-hour rule starts. The timing is for the whole club, in the config as `reminder_days` and `reminder_hour`.

**Q23.** If someone signs up or gets a place from the waiting list after the reminder has already gone out, should they get it straight away or not at all?

**A.** Straight away, one time.

**Q24.** Which changes to a trip (date/time, title, places) should trigger an email, should those waiting get it as well as those going, and should it show old and new details?

**A.** I haven't thought about that. Your call.

**Q25.** If a trip's date changes, does everyone keep their place or must they confirm they can still come, and should a fresh reminder be sent for the new date if one has already gone out?

**A.** I haven't thought about that. Your call.

**Q26.** When a trip is cancelled, who is emailed (those going, waiting or both), can the organiser include a reason, and can a cancellation ever be undone?

**A.** Everyone signed up or waiting is emailed. The trip stays in the list marked `cancelled: true`, because a trip that vanishes makes people phone. I haven't thought about a reason or undoing it.

**Q27.** Should people on the waiting list get a reminder or a final 'you didn't get a place' email, or nothing?

**A.** I haven't thought about that. Your call.

**Q28.** Should organisers be emailed about sign-ups, drop-outs or promotions, especially close to a trip, and if so who: all organisers or only the trip's organiser?

**A.** I haven't thought about that. Your call.

**Q29.** How long should an emailed login link stay valid, and should it work only once? A reusable link helps with double clicks and email scanners, but single use is safer.

**A.** Seven days, and it works more than once. Members open mail days late and click twice, and nothing here is worth stealing.

**Q30.** How long should members stay logged in before needing a new link, and do they need a way to log out, including from all devices after losing a phone?

**A.** Ninety days. I haven't thought about logging out. Your call.

**Q31.** If someone asks for a login link with an address that isn't a member's, should we send nothing but show the same response as for a member?

**A.** Yes. Send nothing, and give exactly the same reply as for a member, or anyone can find out who's in the club.

**Q32.** Should login emails be limited (say a few per address per hour), so nobody can flood a member's inbox or lock them out?

**A.** Yes, at most 3 links per address per hour, counting addresses that aren't members too. After that no mail goes out, but the reply looks the same.

**Q33.** Do you need a record of who signed up, dropped out, was moved or changed something and when, for example to settle disputes, and who should see it?

**A.** I haven't thought about that. Your call.

**Q34.** Should past trips, attendance, names and phone numbers be kept indefinitely or deleted after some period (how long)?

**A.** I haven't thought about that. Your call.

**Q35.** Should members get a confirmation email for things they do themselves (signing up, joining the waiting list, dropping out), or only for changes made by others?

**A.** I haven't thought about confirmations for things they do themselves. When an organiser acts for them, they're emailed.

**Q36.** Should members be emailed when a new trip opens for sign-up?

**A.** I haven't thought about that. Your call.

**Q37.** What time zone is the club in, so that emails show the correct local date and time?

**A.** Everything is in the club's own time zone, set once in the config as `timezone`, `Europe/London` if it's not set. Everyone's in one place, so "9:00" must mean 9:00.

**Q38.** If the server is down when a reminder is due, should it be sent late on restart (as long as the trip hasn't started) or skipped?

**A.** Send it on restart. Each reminder goes out exactly once.

**Q39.** Who will look after the service when something breaks, and is the machine it runs on already backed up, or should the service make its own copies of the data?

**A.** I haven't thought about that. Your call.

**Q40.** Should past and cancelled trips still appear in members' trip list?

**A.** Past trips are left out unless asked for. Cancelled trips stay in the list marked cancelled, so nobody's left wondering.

**Q41.** A member wants two places (themselves and a guest) but only one is free, whether at sign-up, from the front of the waiting list or in the last 24 hours. Should they get the place without the guest (with the guest waiting), should it be held until two are free, should it go to the next person who fits, or should they choose?

**A.** Hold them until two places are free, and let the next person who needs one place go ahead, because an empty seat is worse than a skipped turn. They stay first in line. If only pairs are waiting, offer the single place to them one at a time in order. Each gets `claim_hours` (24 unless changed) to take it without the guest, using `POST /trips/{id}/accept`. In the last 24 hours it's first to accept, as usual.

**Q42.** In the last 24 hours, if a place is free and no waiting member has accepted it yet, can someone who isn't on the waiting list sign up and take it, or do those waiting keep first claim (and if so, until when)?

**A.** The offer to those waiting stays open until the trip starts. I haven't thought about whether someone not on the waiting list can take it in the meantime. Your call.

**Q43.** Should organisers be able to override the limit and queue order, for example to add a member who phones to a full trip, move someone ahead, or restore someone who lost their place by mistake?

**A.** I haven't thought about that. Your call.

**Q44.** Can a member who is already signed up or waiting add, swap, rename or remove their guest without losing their own place or spot in the queue? If they add one to a full trip, does the guest wait on their own while the member keeps their place?

**A.** Adding a guest later is just a second `POST /trips/{id}/signup` with `guest_name`. If the trip is full, it's refused with a plain message and their booking stays as it was, because a guest never waits on their own. I haven't thought about swapping, renaming or removing a guest. Your call.

**Q45.** Might different kinds of trip need their own rules (for example no guests, a different late window, or weekends away lasting several days), or will one set of club-wide rules do?

**A.** One set of club-wide rules, kept in `DATA_DIR/config.json` rather than in code. The numbers will be argued about at the next committee meeting.

**Q46.** When a trip's date or time changes, should everyone going and waiting be emailed the old and new time and keep their place (dropping out if they can't come), with a fresh reminder for the new date?

**A.** I haven't thought about that. Your call.

**Q47.** When you switch over, are there upcoming trips with people already signed up or waiting that must be carried across in their current order, ideally without emailing them all again?

**A.** I haven't thought about that. Your call.

**Q48.** What will actually send the emails in the outbox? Do you have a service or club mailbox in mind, does it limit how many messages you can send per day, and does it delete or move the files once sent?

**A.** The club will move to a mail service later, so make how mail is sent swappable by a setting, `MAIL_SENDER`, naming a module with `send(message)`. By default it writes to the outbox. I haven't thought about which service or its limits.

**Q49.** When a member with a place views who is going, should other people's guests appear by name (first name and initial), as something like "Mary O.'s guest" or an anonymous "guest", or not at all?

**A.** I haven't thought about that. Your call.

**Q50.** Is email the only way you expect to reach members, or are text messages or WhatsApp likely to be wanted, especially for last-day places?

**A.** I haven't thought about that. Your call.

**Q51.** What should a trip tell members beyond title, date and places? Is a free-text description (meeting point, kit, cost, difficulty) enough, and should it appear in the reminder email?

**A.** I haven't thought about that. Your call.

**Q52.** Replying to a trip email would show members the contact organisers' names and personal email addresses. Are all organisers happy with that, or should replies go only to a club contact address?

**A.** Replies go to the trip's contacts, in `reply_to`, because members reply to emails and a person must get them. They only go to the club contact when a trip has no contacts left.

**Q53.** An organiser's login reaches everyone's phone numbers and can add or switch off members. May organiser links be stricter (say, one hour and single use), or must they also last seven days and work more than once?

**A.** I haven't thought about organiser links being different. Your call.

**Q54.** If a member or guest formally asks for their personal data to be erased (UK data protection law can give them that right), should an organiser be able to blank their name, email and phone while keeping an anonymous entry in the trip history?

**A.** I haven't thought about that. Your call.

**Q55.** Does a trip leader or other organiser who is going take one of the limited places through the normal sign-up, like any member?

**A.** I haven't thought about that. Your call.
