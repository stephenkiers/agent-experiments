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

**1.** When a member wants to drop out, they can do it themselves right up to the start of the trip, with no earlier cut-off.

**Client:** Fine.

**2.** When a trip is full, an organiser adding someone cannot go over the limit: that person joins the waiting list, and the organiser raises the number of places first if they really want them on.

**Client:** Fine.

**3.** In the last 24 hours, when a free place has been offered to the waiting list, a member who signs up fresh cannot jump in: they join the list and are sent the same offer, so they can accept it if nobody has yet.

**Client:** Fine.

**4.** In the last 24 hours, when a waiting member phones to say yes, an organiser can accept the free place for them.

**Client:** Fine.

**5.** In the last 24 hours, when a waiting member with a guest wants the offer but only one place is free, they cannot accept unless they first take the guest off.

**Client:** Fine.

**6.** When someone drops out in the last 24 hours, or accepts a freed place then, the trip's contacts are emailed so they can phone anyone who needs it.

**Client:** Fine.

**7.** When a member signs up, joins the waiting list or drops out themselves, they get an email confirming it.

**Client:** Fine.

**8.** When an organiser changes a trip's date or time, everyone keeps their place or spot in the queue, and those going and waiting are emailed the old and new times.

**Client:** Fine.

**9.** When a trip moves after its reminder has gone, those going get a new reminder for the new time.

**Client:** Fine.

**10.** When a trip's title changes, those going and waiting are emailed; a change to the number of places only emails people whose own booking changes.

**Client:** Fine.

**11.** When an organiser cancels a trip, they can give a reason, which is optional and goes in the cancellation email.

**Client:** Fine.

**12.** When a member with a guest no longer wants to bring them, they can remove the guest and keep their own place or spot in the queue, and the freed place goes to the waiting list.

**Client:** Fine.

**13.** When a member drops out, their guest comes off with them; a guest cannot stay on a trip alone.

**Client:** Fine.

**14.** When a member wants to change their guest's name, or add a guest where there is room, they can do so without losing their booking.

**Client:** Fine.

**15.** When a member on the waiting list adds a guest, they keep their spot but now need two free places.

**Client:** Fine.

**16.** When a member brings a guest, other members with a place see them as "Mary O. + guest", without the guest's name; organisers see the guest's name.

**Client:** Fine.

**17.** When members see who is going, everyone with a place is listed; nobody can ask to be hidden.

**Client:** Fine.

**18.** When an organiser goes on a trip, they take a place like anyone else.

**Client:** Fine.

**19.** When someone is on several trips or waiting lists, even on the same day, there is no limit and no warning.

**Client:** Fine.

**20.** When a new trip is created, sign-up opens straight away and stays open until the start, and no announcement email is sent.

**Client:** Fine.

**21.** When a trip needs a meeting point or other notes, organisers can add an optional description, which members see and which goes in the reminder.

**Client:** Fine.

**22.** When someone signs up, no emergency contact, medical notes, age check or membership-paid check is asked for, and any member may join any trip.

**Client:** Fine.

**23.** When a trip has happened, nobody records who turned up, there are no penalties for no-shows or late drop-outs, and there is no payment or deposit.

**Client:** Fine.

**24.** When it comes to managing people, any organiser can add or remove members and make or unmake other organisers, including the first one.

**Client:** Fine.

**25.** When a change would leave the club with no organiser, it is refused.

**Client:** Fine.

**26.** When an organiser adds a new member, that member gets a short welcome email saying how to log in.

**Client:** Fine.

**27.** When a member's name, phone or email needs correcting, an organiser does it; members cannot edit their own details.

**Client:** Fine.

**28.** When a removed member's address is added again, their old record is switched back on with its history, but their old bookings are not restored.

**Client:** Fine.

**29.** When a member asks for their details to be erased, the service has no button for it, and records are kept indefinitely.

**Client:** Fine.

**30.** When you first load your 200 members, organisers add them one at a time; there is no bulk import.

**Client:** Fine.

**31.** When someone tries to change, cancel or add people to a trip that has started, it is refused, so the attendance record stays as it was at the start.

**Client:** Fine.

**32.** When a trip has been cancelled, it cannot be reopened or edited, and no one can sign up; organisers make a new trip instead.

**Client:** Fine.

**33.** When an organiser creates or moves a trip to a time already past, or gives it less than one place or a part of a place, it is refused.

**Client:** Fine.

**34.** When someone who is already on a trip signs up again with nothing new, their booking and queue spot stay as they are and no email is sent.

**Client:** Fine.

**35.** When someone drops out and later signs up again, they go to the back of the queue if the trip is full.

**Client:** Fine.

**36.** When a member asks for a new login link, older links keep working for their seven days.

**Client:** Fine.

**37.** When a member loses their phone, they or an organiser can sign them out everywhere, which also cancels any unused login links; there is also an ordinary log out.

**Client:** Fine.

**38.** When an email cannot be sent, the service tries again every 15 minutes for 24 hours, then leaves it on the failures list; organisers are not emailed about it.

**Client:** Fine.

**39.** When a retry would be pointless, such as a reminder or a place offer after the trip has started, it is no longer sent.

**Client:** Fine.

**40.** When organisers read the history, it also shows members' own sign-ups, drop-outs and acceptances, and automatic moves off the waiting list, so disputes can be settled.

**Client:** Fine.

**41.** When an email is about a trip, it never includes another member's phone number, and only emails to organisers name other members.

**Client:** Fine.

**42.** When members want fewer emails, there is no way to switch any of them off.

**Client:** Fine.

**43.** When a member's name is shortened for the going list, it is the first word and the initial of the last; a one-word name is shown as it is.

**Client:** Fine.

**44.** When an organiser adds a member, name, email and phone are all required.

**Client:** Fine.

**45.** When an organiser who is a contact for a trip is removed or stops being an organiser, they are taken off that trip's contacts.

**Client:** Fine.

**46.** When the service first starts, it creates the settings file with your stated numbers; if no club contact address is filled in, the first organiser's address is used.

**Client:** Fine.

**47.** When someone edits the settings file, the change takes effect after a restart, and a setting that makes no sense stops the service starting, with a message saying why.

**Client:** Fine.

**48.** When the secretary's edit to an email wording file contains a mistake in a fill-in field, the built-in wording is sent instead and the problem is noted on the server.

**Client:** Fine.

**49.** When the service stops or hits an error, it is written to a log on the server but nobody is alerted, so whoever runs the machine needs to check it is up.

**Client:** Fine.

**50.** When data has to be restored from a backup, the person running the machine copies the data folder back; recent sign-ups since that copy are lost and some emails may go out again.

**Client:** Fine.
