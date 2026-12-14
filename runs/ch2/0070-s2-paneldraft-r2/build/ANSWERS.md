# Questions put to the client, and the client's answers

**Q1.** When a place frees up on a full trip, should the first person waiting get it automatically (with an email), or be offered it and have to confirm by a deadline before it passes to the next? Might the order ever be decided by something other than who joined first, such as priority for newer members, a ballot or manual reordering?

**A.** The first person waiting gets it automatically and is emailed, with no confirming. It's fair and it's no work for the organiser. The order is first come, first served and nothing else.

**Q2.** Is there a deadline after which members can no longer drop out themselves and must contact an organiser, and might it differ from trip to trip?

**A.** I haven't thought about that. Your call.

**Q3.** Should the waiting list stop moving at some point before a trip (e.g. 24 or 48 hours), so nobody is given a place too late to use it? If so, what should happen to a place freed after that?

**A.** Yes. In the last 24 hours before a trip a freed place isn't handed out automatically, because someone moved up an hour before may never see it. Everyone waiting is emailed and the first to accept gets it, with `POST /trips/{id}/accept`. The 24 lives in the config as `late_window_hours`.

**Q4.** Can organisers add or remove a particular member on a trip on their behalf (e.g. someone who phones or has no easy email access), including going over the limit?

**A.** Yes, an organiser can sign a member up or drop them out on their behalf by passing `member_id`, and the member gets an email about it. Some members phone, so it has to work. Going over the limit I haven't thought about. Your call.

**Q5.** If an organiser reduces places below the number already going, should the change be refused, should the last to get a place move to the front of the waiting list, or should everyone keep their place with the trip over capacity?

**A.** Everyone keeps their place and the trip is over-full. It takes no more sign-ups and the organiser sorts it out. The tool doesn't throw anyone off a trip by itself.

**Q6.** May ordinary members see who else is going or waiting (names only, never phone numbers), or only the counts and their own status, with names and numbers visible to organisers alone?

**A.** A member who has a place sees the others going as first name and initial, like "Mary O.", in a `going` list. A member without a place sees only how many are going. Full names and phone numbers are for organisers only, because phone numbers mustn't get around.

**Q7.** Is it strictly one place per member, or might members bring guests or book for other people, such as family?

**A.** A member may bring one guest per trip. The guest is named with `guest_name` and takes a place. Partners come along, but more than one guest would crowd members out.

**Q8.** Do any members share an email address, such as couples, and if so how should they sign up as separate people?

**A.** Every member has to have their own address, and adding a second member with the same address is refused. Addresses are compared ignoring case and spaces.

**Q9.** Do members need to see more than title, start time and places, such as meeting point, description, difficulty, distance, cost, what to bring, or an end date for multi-day trips?

**A.** I haven't thought about that. Your call.

**Q10.** Until when can members sign up or join the waiting list (right up to the start?), and do trips need an opening or closing date for sign-up? Do you expect these rules to change or vary between trips?

**A.** Right up to the start. Nobody can sign up once the trip has started. Opening or closing dates, and whether that varies, I haven't thought about. Your call.

**Q11.** Is there any limit on how many upcoming trips or waiting lists one member can be on, including trips on the same day or overlapping?

**A.** I haven't thought about that. Your call.

**Q12.** How long before a trip should the reminder go out, should there be just one, might this vary by trip, and should people on the waiting list get one too?

**A.** One reminder, 2 days before at 09:00 club time, and only to people with a place. It should say how to drop out. Two days gives time to fill a freed place before the 24-hour rule starts. It's set once for the club in the config as `reminder_days` and `reminder_hour`, not per trip.

**Q13.** If someone gets a place after the reminder time has passed (late sign-up or promotion), should they get a reminder straight away?

**A.** Yes. They get the reminder straight away, once.

**Q14.** If a trip's date or time changes, should everyone keep their place or have to confirm again, and should a new reminder be sent even if one has already gone out?

**A.** I haven't thought about that. Your call.

**Q15.** Which changes (new time, new title, places, cancellation) should be emailed, and to those going only or those waiting too? Should a cancellation include a reason?

**A.** A cancellation is emailed to everyone signed up or waiting. The trip stays in the list with `cancelled: true`, because a trip that vanishes makes people phone. The other changes and a reason I haven't thought about. Your call.

**Q16.** Can there be several organisers who can each add or remove members and other organisers (including the first one), or should some of that be reserved for one person, bearing in mind the club must never be left with no organiser?

**A.** Any organiser can do anything on any trip. Whether some of it is reserved for one person I haven't thought about. Your call.

**Q17.** Should every organiser manage every trip, or only those they created? Does each trip need a named leader, or a leader role that can manage only that trip?

**A.** Every organiser can manage every trip. Each trip has `contacts`, a list of organisers that starts as whoever made it and can be changed with `PATCH /trips/{id}`, and replies to that trip's mail go to all of them. If none are left, replies go to the `club_contact` in the config.

**Q18.** When a member is removed from the club, should they be logged out at once, taken off all upcoming trips and waiting lists (moving waiting people up), and emailed about it?

**A.** They're switched off, not deleted, so they can't log in. Their places on future trips are freed and passed on to people waiting by the normal rules. They don't get an email about it.

**Q19.** When someone is removed or leaves, should their details and trip history be kept or erased, and after how long? Should past attendance lists be deleted automatically, and can a removed member be re-added with the same email?

**A.** Kept. The record is switched off, not deleted, and past trips still show them, because the club wants its trip history. How long to keep things and re-adding the same address I haven't thought about. Your call.

**Q20.** Is anyone under 18 or otherwise in need of extra protection, and do organisers need safety information at sign-up, such as an emergency contact or medical notes?

**A.** I haven't thought about that. Your call.

**Q21.** Might some trips restrict who can sign up, for example by paid-up membership, experience level or age?

**A.** I haven't thought about that. Your call.

**Q22.** Do you expect to charge for trips or take deposits at some point?

**A.** I haven't thought about that. Your call.

**Q23.** Can only people an organiser has added get a login link, with unknown or removed addresses seeing the same reply but getting no email, or should people be able to join the club themselves?

**A.** Only people an organiser has added. Nobody joins themselves, because open sign-up invites strangers on to trips. Asking for a link gives the same reply whether or not the address is a member, so nobody can find out who's in the club.

**Q24.** How long should an emailed login link stay valid, and should it stop working after one use or when a newer one is requested? Note that some email scanners open links and people reclick old emails.

**A.** Seven days, and it can be used more than once. Members open mail days late and click twice, and nothing here is worth stealing. Whether a newer link cancels an older one I haven't thought about. Your call.

**Q25.** How long should someone stay logged in before needing a new link, and do you need a logout or "sign me out everywhere" option for a lost phone?

**A.** 90 days. A logout option I haven't thought about. Your call.

**Q26.** Do you have an existing member list to load in one go, or will organisers add all 200 one at a time?

**A.** I haven't thought about that. Your call.

**Q27.** Should organisers be emailed when someone drops out or is promoted (always, or only close to the trip) or when an email fails, and if so all organisers or just the trip's creator?

**A.** I haven't thought about that. Your call.

**Q28.** Do organisers count towards a trip's places like anyone else when they go?

**A.** I haven't thought about that. Your call.

**Q29.** What time zone should times in emails and reminders be shown in (e.g. UK local time, including daylight saving changes)?

**A.** The club's own time zone, set once as `timezone` in the config, `Europe/London` if it isn't set. It applies to everything sent and shown, and times are written as 24-hour HH:MM. Everyone's in one place, so 9:00 must mean 9:00.

**Q30.** Do organisers need a history of who signed up, dropped out, removed members or changed or cancelled trips, and when, for disputes or reporting?

**A.** Yes. Anything an organiser does for someone else, or to a trip, is recorded with who and when, and organisers can read it at `GET /log`. When a member says "I never dropped out", someone has to be able to check.

**Q31.** Do organisers need to record who actually turned up, or should repeated late drop-outs or no-shows lead to a penalty or block?

**A.** I haven't thought about that. Your call.

**Q32.** Should members be able to update their own name, phone number and email address?

**A.** I haven't thought about that. Your call.

**Q33.** Should the trip list show only upcoming trips, or past and cancelled ones too?

**A.** Upcoming trips soonest first, with past ones left out unless asked for. Cancelled trips stay in the list marked `cancelled: true` so they don't just vanish.

**Q34.** Once a trip has started or been cancelled, should sign-ups, drop-outs and edits all be refused, and might you ever need to reopen a cancelled trip?

**A.** Once a trip has started, sign-ups and drop-outs are refused with a plain message that it has started. The record still shows the person as going. Edits after the start and reopening a cancelled trip I haven't thought about. Your call.

**Q35.** Besides reminders and changes, should members be emailed when first added, to confirm their own sign-ups and drop-outs, or when a new trip opens? Should they be able to choose which emails they receive?

**A.** I haven't thought about that. Your call.

**Q36.** Should emails to members ever include other members' names or contact details, or only information about the recipient and the trip?

**A.** I haven't thought about that. Your call.

**Q37.** Should repeated login-link requests for one address be limited (e.g. 3 per 15 minutes), so nobody can flood a member's inbox?

**A.** Yes. At most 3 links per address per hour, counting addresses that aren't members too. The reply stays the same either way.

**Q38.** If the server was down when a reminder was due, should it be sent on restart as long as the trip hasn't started, or skipped if very late?

**A.** Each reminder is sent exactly once, restart or not. So if it's due and hasn't gone, it goes out on restart.

**Q39.** Do you know which real email service you will use later, and do you expect to need other channels, such as text messages, in the next year or so?

**A.** We'll move to a mail service later, but I don't know which. So the way mail is sent has to be swappable by a setting, `MAIL_SENDER`, without touching the rest. Text messages I haven't thought about.

**Q40.** Will someone at the club need to edit the wording of emails without a programmer?

**A.** Yes. The secretary will want to reword them. Each kind of mail should be its own text file in a `templates/` folder.

**Q41.** What goes wrong most often with how you run sign-ups today that this service must put right?

**A.** An empty seat on a full trip is the worst of it, so a freed place has to reach someone who'll use it. Ask me about specifics.

**Q42.** If a single place frees up and the first person waiting has a guest, should the member be offered it alone, be passed over for the next person who fits, or should everyone wait until two places are free?

**A.** They're passed over for the next person who needs only one place, but they stay first in line and move up when two places are free. An empty seat is worse than a skipped turn.

**Q43.** If there isn't room for both a member and their guest, whether at sign-up or when adding a guest later, should the member take or keep a place while only the guest waits, or should both wait? And can a guest be added or removed without the member losing their own place or spot in the queue?

**A.** Both wait together, because a guest never waits alone. If a member tries to add a guest later on a full trip, which is a second `POST /trips/{id}/signup` with `guest_name`, it's refused with a plain message and their booking stays as it was. Removing a guest I haven't thought about. Your call.

**Q44.** In the last 24 hours, if people are still waiting and a place is free, is it reserved for those on the waiting list, or can a member who isn't on it sign up and take it?

**A.** I haven't thought about that. Your call.

**Q45.** Some members phone and may not see email, so should the organisers on a trip be emailed when news such as a promotion, a late free place or a late drop-out might need a phone call?

**A.** I haven't thought about that. Your call.

**Q46.** In the going list members see, how should a guest appear: by name like a member, only as "Mary O. + guest", or not at all?

**A.** I haven't thought about that. Your call.

**Q47.** Might a member ever need to be left off the going list that other members see (for example because of a harassment concern), while organisers still see them?

**A.** I haven't thought about that. Your call.

**Q48.** Trip mail replies go to the trip's contacts, so members would see those organisers' personal email addresses. Is that all right, or should only a shared club address ever be shown?

**A.** That's fine. They reply to emails and a person has to get it, so `reply_to` lists the trip's contacts. Only if none are left does it go to the `club_contact` address.

**Q49.** If a member asks for their personal details to be erased, should an organiser be able to remove their name, email and phone while keeping an anonymous entry in the trip history?

**A.** I haven't thought about that. Your call.

**Q50.** If an email can't be sent (mail service down or address rejected), how long should we keep retrying, and who at the club should be told if it still fails?

**A.** The action still goes through, because a sign-up mustn't be lost just because the mail is down. The failed mail is kept and organisers can see the list at `GET /mail/failures`. How long to retry I haven't thought about. Your call.

**Q51.** Do you run, or expect to run, different kinds of trip (say coach outings or overnight stays) that would need their own rules or extra details?

**A.** I haven't thought about that. Your call.

**Q52.** Is there anything the committee has already talked about adding in the next year or so, such as payments, weekends away or membership renewals?

**A.** I haven't thought about that. Your call.

**Q53.** Which rules do you think the committee is most likely to change its mind about, for example one guest per trip, the 24-hour late window or the reminder timing?

**A.** The numbers. They'll be argued about at the next committee meeting, so they all live in `DATA_DIR/config.json`, not in the code.

**Q54.** Who will run the server day to day, and if it stops or hits errors, how should they or an organiser find out?

**A.** I haven't thought about that. Your call.

**Q55.** What backups will the machine running this have, and if data had to be restored from yesterday's copy, is it acceptable that some recent sign-ups are lost and some emails go out twice?

**A.** I haven't thought about that. Your call.

# The plan a developer sent the client, and what the client said

**1.** When a place frees up more than 24 hours before a trip, the first person waiting gets it automatically and is emailed. The order is strictly first come, first served.

**Client:** Fine.

**2.** In the last 24 hours, everyone waiting is emailed about a free place and the first to accept gets it. While someone waiting could use that place, a member who isn't on the list can't jump in and take it; they join the list and can then accept too.

**Client:** Fine.

**3.** If one place is free and the first person waiting has a guest, the next person needing only one place gets it (or can accept it). The pair stay first in line until two places are free.

**Client:** Fine.

**4.** A member can bring one named guest, who takes a place. A member and guest who don't both fit wait together. Adding a guest later when there's no room is refused, and the booking stays as it was.

**Client:** Fine.

**5.** A member can remove their guest and keep their own place or spot in the queue. Dropping out altogether removes both. If there is room, or the member is still waiting, they can add or rename a guest without losing their spot.

**Client:** Fine.

**6.** Members can drop out by themselves right up to the start of a trip, with no earlier deadline. Once it has started, sign-ups and drop-outs are refused with a plain message.

**Client:** Fine.

**7.** An organiser signing someone up for a full trip puts them on the waiting list, unless the organiser explicitly says to go over the limit. Only organisers can go over it.

**Client:** Fine.

**8.** Organisers can sign members up, add a guest for them or drop them out, and the member is emailed about it.

**Client:** Fine.

**9.** Organisers count towards a trip's places like anyone else.

**Client:** Fine.

**10.** There is no limit on how many trips or waiting lists a member can be on, even for trips on the same day.

**Client:** Fine.

**11.** Sign-ups open as soon as a trip is created and close when it starts. There are no separate opening or closing dates.

**Client:** Fine.

**12.** A trip has only a title, start date and time, number of places and organiser contacts. There is no meeting point, description, cost or end date.

**Client:** Fine.

**13.** If a trip's date or time changes, everyone keeps their place or spot in the queue, and everyone going or waiting is emailed the new time. They don't have to confirm again.

**Client:** Fine.

**14.** If the date or time changes after a reminder has gone out, those going get a new reminder when it is due for the new time, or straight away if that moment has already passed.

**Client:** Fine.

**15.** A change of title is emailed to everyone going or waiting. Changes to the number of places or the contacts are not announced, though anyone who gets a place as a result is told.

**Client:** Fine.

**16.** A cancellation is emailed to everyone going or waiting, with no reason given. The trip stays in the list marked as cancelled, takes no more sign-ups or changes, and can't be reopened; you would create a new one.

**Client:** Fine.

**17.** Once a trip has started it can't be edited or cancelled.

**Client:** Fine.

**18.** If places are added, waiting people get them under the same rules as any freed place. If places are reduced below the number going, everyone keeps their place and nobody new is added.

**Client:** Fine.

**19.** One reminder goes to each person with a place, 2 days before at 09:00 club time, saying how to drop out. Anyone who gets a place after that time gets it straight away. People waiting get none.

**Client:** Fine.

**20.** A reminder missed because the server was down is sent on restart if the trip hasn't started. Nobody gets the same reminder twice.

**Client:** Fine.

**21.** Members get a confirmation email when they sign up, join the waiting list, change their guest or drop out. They can't switch any emails off.

**Client:** Fine.

**22.** The trip's organiser contacts are emailed about drop-outs, promotions, late acceptances and late free places in the last 24 hours, so they can phone people. At other times they aren't emailed about these.

**Client:** Fine.

**23.** Emails to members mention only the recipient, their guest and the trip, never other members. Alerts to organisers name the member concerned but contain no phone numbers.

**Client:** Fine.

**24.** A member with a place sees the others going as first name and initial, shown as "Mary O. + guest" if they bring one. Guests' names are visible only to organisers. A member without a place sees only the number of places taken.

**Client:** Fine.

**25.** Nobody can be hidden from the list that other members with a place see.

**Client:** Fine.

**26.** Organisers see the full names and phone numbers of everyone going and waiting, plus their guests' names.

**Client:** Fine.

**27.** Replies to trip emails go to all that trip's organiser contacts, so members see their addresses. If a trip has no contacts left, replies go to the club contact address.

**Client:** Fine.

**28.** Any organiser can do anything, including adding or removing other organisers, the first one too. Nothing is reserved for one person, but removing the last organiser is refused.

**Client:** Fine.

**29.** Only organisers add members, one at a time, with a name and email (phone optional). There is no loading of an existing list and no welcome email.

**Client:** Fine.

**30.** No two members can share an email address, ignoring capitals and spaces.

**Client:** Fine.

**31.** Members and organisers can't edit anyone's name, phone or email in this first version.

**Client:** Fine.

**32.** A removed member is logged out at once and can't log in. They and their guest come off future trips without an email to them, waiting people move up, and past trips still show them.

**Client:** Fine.

**33.** Adding a removed member's email address again switches their old record back on, with the new name and phone and their history. Their old future bookings don't come back.

**Client:** Fine.

**34.** Records and trip history are kept indefinitely. There is no tool for erasing someone's personal details.

**Client:** Fine.

**35.** Only people already added can get a login link. The reply is the same for any address, and no more than 3 links per address are sent in an hour.

**Client:** Fine.

**36.** A login link works for 7 days and can be used more than once. Asking for a newer link doesn't cancel older ones.

**Client:** Fine.

**37.** People stay logged in for 90 days. They can log out on one device or sign out everywhere, for instance after losing a phone.

**Client:** Fine.

**38.** The trip list shows upcoming trips, soonest first, including cancelled ones. Past trips appear only when asked for.

**Client:** Fine.

**39.** A new trip must start in the future and have at least 1 place.

**Client:** Fine.

**40.** There are no restrictions on who can sign up for a trip by membership payment, experience or age.

**Client:** Fine.

**41.** No emergency contacts, medical notes or extra protections for under-18s are stored.

**Client:** Fine.

**42.** There are no payments or deposits, and no different rules for coach outings or weekends away.

**Client:** Fine.

**43.** Attendance and no-shows aren't recorded, and there are no penalties for late drop-outs.

**Client:** Fine.

**44.** No text messages are sent. All notices are by email.

**Client:** Fine.

**45.** Organisers can read a record of who did what and when, covering changes to trips, members and anything done on someone's behalf. It also records members' own sign-ups and drop-outs, to settle disputes.

**Client:** Fine.

**46.** If an email can't be sent, the action still goes through. Sending is retried at growing intervals for 24 hours, then stops, and the email stays on the organisers' failed-mail list. Nobody is separately alerted.

**Client:** Fine.

**47.** All times shown or sent use the club's time zone (Europe/London unless changed), in 24-hour form.

**Client:** Fine.

**48.** The secretary can reword each kind of email by editing its own text file in the templates folder.

**Client:** Fine.

**49.** The settings file holds the late window (24 hours), reminder days (2) and hour (9), guests per member (1), login link life (7 days), login length (90 days), link limit (3 an hour), time zone and club contact. Changes apply after a restart.

**Client:** Fine.

**50.** If no club contact address is set, the first organiser's address is used.

**Client:** Fine.

**51.** Emails are written to the outbox folder for now. A real mail service can be plugged in later using the mail sender setting.

**Client:** Fine.

**52.** Whoever runs the server is responsible for backing up its data folder. Restoring an older copy loses later sign-ups and may send some emails again.

**Client:** Fine.

**53.** If the server stops or hits an error, it is recorded on the machine running it. It doesn't alert anyone, so someone at the club needs to keep an eye on it.

**Client:** Fine.
