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

**Q56.** In the next two years, might the membership list be kept somewhere else, such as a spreadsheet or membership system, that this service would need to import from or stay in step with?

**A.** I haven't thought about that. Your call.

**Q57.** If the club moved to a different tool or stopped using this one, what would you need to take with you (members, trip history, the log), and in what form, such as spreadsheet files?

**A.** Everything has to come out whole as one JSON file: members, trips, places, waiting order, the organiser log and the failed mail. An organiser gets it from `GET /export`, and a new server started with `IMPORT_FILE` and an empty `DATA_DIR` picks up exactly where it left off. The club must be able to leave. Spreadsheet files I haven't thought about. Your call.

**Q58.** Might this service need to serve more than one club or separate section, for example another walking group sharing it or a merger, each with its own members, trips and organisers?

**A.** I haven't thought about that. Your call.

**Q59.** If the organisers or whoever looks after the server moved on, what must the next volunteer be able to do without a programmer, such as appoint a new organiser, restore access when none can log in, or move it to another machine?

**A.** They must be able to move it to another machine without losing anything. They take the one file from `GET /export` and start the new server with `IMPORT_FILE`. Ask me about specifics.

**Q60.** Might anything else need to read from or feed into it within two years, such as a public website listing trips, members' phone calendars or a WhatsApp group?

**A.** I haven't thought about that. Your call.

**Q61.** Could people who aren't members, such as visitors trying a walk or members of another club, need to come on trips in the next two years?

**A.** Only as a member's guest. A member may bring one named guest per trip, given as `guest_name`, and the guest takes a place. Partners come along, but more than one would crowd members out.

**Q62.** Do you expect the club or its trips to grow or change shape much in two years, for example to many more members, regular weekly walks that repeat, or multi-day weekends away?

**A.** I haven't thought about that. Your call.

**Q63.** Is there anything that would make the club give up on this service within two years that we should guard against from the start?

**A.** Being stuck with a tool nobody can look after once the volunteer who set it up leaves. That's what the committee worries about. Ask me about specifics.

# The plan a developer sent the client, and what the client said

**1.** In the last 24 hours, a free place can be taken only by someone on the waiting list. A member who signs up then, while others are waiting, joins the end of the list and may also accept the place, and whoever accepts first gets it.

**Client:** Fine.

**2.** If you accept a late place after someone else has taken it, you are told it has gone and you stay where you were on the waiting list. Someone with a guest can accept only if there is room for both.

**Client:** Fine.

**3.** Members can drop out themselves at any time until the trip starts, with no earlier deadline on any trip.

**Client:** Fine.

**4.** Organisers cannot put anyone over the limit. On a full trip, a person they sign up joins the waiting list, and the organiser must add a place to get them on.

**Client:** Fine.

**5.** If an organiser adds places, people waiting move up in order and are emailed. In the last 24 hours they are instead all emailed that there is a place to accept.

**Client:** Fine.

**6.** If a trip's date or time changes, everyone keeps their place or spot in the queue and is emailed the old and new times. Anyone who can't make it has to drop out.

**Client:** Fine.

**7.** A trip moved to a new date or time gets a new reminder for that date, even if one has already gone. If the new reminder time has already passed, people with a place get it at once.

**Client:** Fine.

**8.** A change of title or number of places alone sends no email, except to people who get a place or a late offer because of it.

**Client:** Fine.

**9.** Cancelling a trip asks for no reason. An organiser can type one if they like, and it is included in the cancellation email.

**Client:** Fine.

**10.** A cancelled trip cannot be reopened; an organiser makes a new one. Cancelled trips refuse sign-ups, drop-outs and changes, and send no reminders.

**Client:** Fine.

**11.** Once a trip has started, organisers cannot change or cancel it, or sign people up or drop them out. A new trip must have a start time in the future and at least one place.

**Client:** Fine.

**12.** To remove a guest, the member sends their sign-up again with the guest's name left blank. The member keeps their place or queue spot, and a freed place goes to the waiting list.

**Client:** Fine.

**13.** A member can add a guest later if there is a free place, or while still waiting, without losing their spot. Sending a different guest name simply renames the guest.

**Client:** Fine.

**14.** Dropping out takes the guest off too. A member who drops out and signs up again goes to the back of the queue.

**Client:** Fine.

**15.** Signing up twice changes nothing and shows your current status. Dropping out of a trip you are not on is refused with a plain message.

**Client:** Dropping out of a trip you're not on shouldn't be refused. Like signing up twice, it should succeed with a 200 and show your current state. They click twice, and an error makes them phone.

**16.** Members can be on any number of trips and waiting lists, even ones on the same day or at overlapping times.

**Client:** Fine.

**17.** Sign-up opens as soon as a trip is created. No trip has separate opening or closing dates, or limits on who can join by experience, age or paid-up membership.

**Client:** Fine.

**18.** Organisers take up a place like anyone else when they go.

**Client:** Fine.

**19.** A trip shows only its title, start time and places. There is no meeting point, description, cost or end date.

**Client:** Fine.

**20.** Members get an email confirming their own sign-up, waiting list place or drop-out. A new member gets a welcome email when added, and nobody is emailed just because a new trip opens.

**Client:** Fine.

**21.** Members cannot choose which emails they receive.

**Client:** Fine.

**22.** The trip's contacts are emailed when a drop-out or removal in the last 48 hours affects who is going, when someone is moved up or accepts a place in that time, so they can phone if needed.

**Client:** Fine.

**23.** Emails to members never include other members' names, phone numbers or addresses. The exception is that replies go to the trip's organisers.

**Client:** Fine.

**24.** Emails to organisers about a late change name the member and give their phone number.

**Client:** Fine.

**25.** In the list of who is going, a member's guest appears as "Mary O. + guest", without the guest's name. Organisers see the guest's full name.

**Client:** Fine.

**26.** No member can be hidden from the list of who is going.

**Client:** Fine.

**27.** Any organiser can add or remove members and organisers, including the first one. The last remaining organiser cannot be removed or made an ordinary member.

**Client:** Fine.

**28.** Organisers can change a member's name, phone, email address and organiser status. Members cannot change their own details.

**Client:** Fine.

**29.** Adding someone with the address of a removed member switches their old record back on, with their history. Their old places and queue spots are not restored.

**Client:** Fine.

**30.** A removed member is also taken off the contacts of any trip, and their login links stop working at once.

**Client:** Fine.

**31.** Removed members' details and all trip history are kept indefinitely. Nothing is deleted automatically.

**Client:** Fine.

**32.** If someone asks to be erased, an organiser can remove them as a member and then erase their name, email and phone. Past trips and the log show "Former member", and their guests' names are erased too.

**Client:** Fine.

**33.** Asking for a new login link does not cancel earlier ones; each works for its full seven days.

**Client:** Fine.

**34.** Members can sign out of the device they are using, or sign out everywhere if they lose a phone. An organiser can also sign a member out everywhere.

**Client:** Fine.

**35.** The log also records members' own sign-ups, drop-outs and accepted places, and automatic moves off the waiting list, so disputes can be checked. Log entries cannot be edited.

**Client:** Fine.

**36.** If an email cannot be sent, it is retried for 24 hours, then left on the failed list. Organisers are not emailed about failures; they need to check that list.

**Client:** Fine.

**37.** A reminder that is still unsent when the trip starts is dropped, and so is any other out-of-date offer of a place.

**Client:** Fine.

**38.** The existing members are added one at a time. There is no spreadsheet loading or spreadsheet download, only the single export file.

**Client:** Fine.

**39.** The export file also carries your settings, your reworded emails and which reminders have gone. It does not carry logins, so everyone asks for a new link after a move.

**Client:** Fine.

**40.** The export file holds everyone's phone numbers and addresses, so only organisers can get it, and each download is recorded in the log.

**Client:** Fine.

**41.** If the new server already has data, the import file is ignored with a warning, so nothing is ever overwritten.

**Client:** Fine.

**42.** On first start, a settings file is created with the usual values. Changes to it take effect after a restart, and a mistake in it stops the server with a message saying what is wrong.

**Client:** Fine.

**43.** If the secretary's edit breaks an email's wording file, or the file is missing, the standard wording is sent instead and the problem is noted in the server's error record.

**Client:** Fine.

**44.** The first organiser starts with a placeholder name and no phone number, which they can fill in. Restarting the server never brings them back if they have since been removed.

**Client:** Fine.

**45.** Errors are written to a file on the server. Nobody is alerted if the server stops, so whoever runs it has to check that it is up.

**Client:** Fine.

**46.** The service makes no backups of its own. Whoever runs the machine must back up its data folder, and restoring an older copy loses later changes and may send some emails again.

**Client:** Fine.

**47.** A short written guide will explain how to start, back up, move and configure the service, so a new volunteer can take it over.

**Client:** Fine.

**48.** No emergency contacts, medical notes or ages are collected, and there are no special protections for under-18s.

**Client:** Fine.

**49.** There are no payments or deposits, attendance marking, or penalties for no-shows or late drop-outs.

**Client:** Fine.

**50.** The service is for one club only, with no text messages, calendar feeds, public trip page, WhatsApp link, repeating walks or multi-day trips.

**Client:** Fine.
