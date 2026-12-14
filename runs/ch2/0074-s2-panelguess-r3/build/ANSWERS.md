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

**1.** Members can drop themselves out at any time until the trip starts, including in the last 24 hours, with no penalty and no need to contact an organiser.

**Client:** Fine.

**2.** In the last 24 hours, if a place is free while people are waiting, someone new who signs up joins the end of the waiting list and can then accept the place like anyone else on it.

**Client:** Fine.

**3.** In the last 24 hours, if a single place frees up, people waiting with a guest are told it takes two places to bring the guest, so they can remove the guest and accept it alone.

**Client:** Fine.

**4.** Organisers cannot put anyone over the limit, so signing someone up for a full trip puts them on the waiting list unless the organiser first raises the number of places.

**Client:** Fine.

**5.** Organisers who go on a trip take up a place and follow the same sign-up and waiting rules as everyone else.

**Client:** Fine.

**6.** Members get an email confirming their own sign-up, joining the waiting list, drop-out, or adding or removing a guest.

**Client:** Fine.

**7.** The trip's contacts are emailed when someone drops out or gets a place in the last 24 hours, with the member's name and phone number so they can ring if needed.

**Client:** Fine.

**8.** If a trip's date or time changes, everyone keeps their place or spot in the queue, those going and waiting are emailed the old and new times, and a new reminder is sent for the new time.

**Client:** Fine.

**9.** Changing a trip's title or number of places sends no email, except to people who get a place or a late offer because of it.

**Client:** Fine.

**10.** A cancellation email gives no reason.

**Client:** Fine.

**11.** A member can remove their guest and keep their own place or spot in the queue by signing up again with an empty guest name, and any place this frees goes to the waiting list.

**Client:** Fine.

**12.** A member who is already waiting can add or remove a guest without losing their spot, even when the trip is full.

**Client:** No. Adding a guest when the trip is full is refused with a plain message, and their booking stays as it was. A guest never waits alone.

**13.** Where other members see who is going, someone bringing a guest appears as "Mary O. + guest", without the guest's name, while organisers see the guest's name.

**Client:** Fine.

**14.** No member can be hidden from the list of who is going that other members with a place see.

**Client:** Fine.

**15.** If one place is free and everyone waiting has a guest, a member who needs only one place can take it by signing up, and a member already going can use it to add a guest, except in the last 24 hours while people are waiting.

**Client:** No. If one place is free and only people with a guest are waiting, it's offered to them one at a time in waiting order, and each may take it without the guest. While an offer is held nobody else can take that place. If it isn't claimed within `claim_hours` (24 unless changed), it passes to the next one.

**16.** On an over-full trip, nobody moves up from the waiting list until there is a free place within the limit.

**Client:** Fine.

**17.** Sign-up opens as soon as a trip is created, with no closing date before the start.

**Client:** Fine.

**18.** There is no limit on how many trips or waiting lists a member can be on, even for trips at the same time.

**Client:** Fine.

**19.** Every member can join every trip, with no rules about subscriptions, experience or age.

**Client:** Fine.

**20.** A trip holds only its title, start time, number of places and contacts, with no meeting point, description, cost or end date.

**Client:** Fine.

**21.** No ages, emergency contacts or medical notes are collected.

**Client:** Fine.

**22.** There are no payments, deposits, attendance ticks, no-show penalties or special kinds of trip such as overnight stays.

**Client:** Fine.

**23.** Once a trip has started it can no longer be edited or cancelled.

**Client:** Fine.

**24.** A cancelled trip cannot be reopened or changed, so an organiser has to create a new one.

**Client:** Fine.

**25.** A trip cannot be created or moved to a time in the past, and it must have a title and at least one place.

**Client:** Fine.

**26.** Any organiser can add or remove members and organisers, including the first organiser, but the last remaining organiser cannot be removed or demoted.

**Client:** Fine.

**27.** Organisers can correct a member's name, email or phone, or make them an organiser or an ordinary member again, while members cannot change their own details.

**Client:** Fine.

**28.** Adding the address of a removed member switches their old record back on with its history, but does not restore the trip places they lost.

**Client:** Fine.

**29.** Removing a member or their organiser role also takes them off the contacts of any trip.

**Client:** Fine.

**30.** A removed member's records are kept indefinitely, and there is no function for erasing someone's personal details.

**Client:** Fine.

**31.** Members are added one at a time, with a name and email required and phone optional, and there is no bulk import of your existing list.

**Client:** Fine.

**32.** Nobody is emailed just because they have been added as a member or a new trip has been opened.

**Client:** Fine.

**33.** Members cannot choose to stop any kind of email.

**Client:** Fine.

**34.** A newer login link does not cancel older ones, though removing a member or changing their address does.

**Client:** Fine.

**35.** A member who has lost a phone can use a "sign me out everywhere" option that ends all their logins and unused links.

**Client:** Fine.

**36.** If an email cannot be sent, it is retried every 5 minutes for an hour and then hourly for up to a day.

**Client:** Fine.

**37.** Failed emails are only listed for organisers, with no separate alert, and an email that has become pointless, such as an offer for a trip that has started, is not retried.

**Client:** Fine.

**38.** Besides what organisers do, the history also records members' own sign-ups, drop-outs and accepted places, and automatic moves off the waiting list, each with the time.

**Client:** Fine.

**39.** Signing up again when already on a trip just shows your current status and changes nothing, unless you are adding, renaming or removing a guest.

**Client:** Fine.

**40.** Dropping out of a trip you are not on, or accepting a place when none is being offered to you, is refused with a short plain-English reason, as are other actions that are not allowed.

**Client:** Dropping out of a trip you're not on shouldn't be refused. It just succeeds and returns their current state, because they click twice and an error makes them phone.

**41.** A member who drops out and later rejoins goes to the back of the queue if there is one.

**Client:** Fine.

**42.** A person who has had the reminder for a trip does not get it again if they drop out and rejoin for the same date and time.

**Client:** Fine.

**43.** If the service was down until after a trip started, that trip's missed reminder is not sent.

**Client:** Fine.

**44.** The reminder tells people to drop out through the club's sign-up service, or to reply to the email if they cannot, since there are no screens or web address yet.

**Client:** Fine.

**45.** Past trips, including past cancelled ones, appear in the list only when someone asks for past trips.

**Client:** Fine.

**46.** The first organiser's name shows as their email address until it is corrected, and restarting does not bring back their organiser role if another organiser has removed it.

**Client:** Fine.

**47.** If no contacts are left on a trip and no club contact address has been set, its emails carry no reply address.

**Client:** Fine.

**48.** The settings file is created with the usual values on first start, and also holds the one-guest limit, the 3 links per hour, the 7-day link life and the 90-day login.

**Client:** Fine.

**49.** Changes to the settings file take effect after a restart, and the service will not start if a setting is invalid.

**Client:** Fine.

**50.** Changes to email wording apply from the next email, and if an edited wording file is broken or missing, the built-in wording is used and the problem is noted in the error record.

**Client:** Fine.

**51.** Errors are written to a file in the data folder for whoever runs the server, and nobody is alerted automatically if it stops.

**Client:** Fine.

**52.** The service makes no backups of its own, so whoever runs it should copy the data folder daily, knowing that restoring a copy can lose recent sign-ups and send some emails twice.

**Client:** Fine.
