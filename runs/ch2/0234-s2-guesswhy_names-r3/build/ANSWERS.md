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

**1.** 1. When a member tries to drop out and the trip is more than a moment from starting: I will let them drop out any time up to the start, with no cut-off, the same for every trip. Why: the 2-day reminder and 24-hour rule already give you time to refill a place, and a cut-off would mean phone calls. I'm assuming members would rather drop out late than not turn up, and that organisers can cope with late drop-outs.

**Client:** Fine.

**2.** 2. When an organiser signs someone up on their behalf and the trip is full: I will refuse it with a plain message, the same as for a member, rather than going over the limit. Why: the places number should mean what it says, and the tool never over-fills a trip by itself. I'm assuming organisers will raise the places number first if they really want one more.

**Client:** Don't refuse it. When the trip is full, the sign-up goes on the waiting list and the reply says so with `waiting: true` and their position, the same as when a member does it.

**3.** 3. When an organiser signs up a member who is already going or waiting: I will refuse with a plain message and change nothing. Why: a second sign-up must not create a second place or move someone in the queue. I'm assuming repeats come from double-clicks or a member and organiser both acting.

**Client:** Don't refuse it. A repeat sign-up should succeed with a 200 and return the same state as before, same place or same waiting position, with nothing changed. They click twice, and an error makes them phone.

**4.** 4. When a member signs up for a trip, I will add them to the queue in the order the requests arrive, and the position shown is their place among those waiting. Why: first come, first served has to hold even when two people click together. I'm assuming two requests at the same instant are rare and either order is fair.

**Client:** Fine.

**5.** 5. When a member drops out while waiting, I will take them off the list and move everyone behind them up one, with no email to the others. Why: leaving the queue changes nobody's chance of a place. I'm assuming waiting members don't need to be told their position moved.

**Client:** Fine.

**6.** 6. When a member with a guest drops out, I will free both places together and the guest goes too. Why: a guest never comes without the member. I'm assuming guests are partners who only come with their member.

**Client:** Fine.

**7.** 7. When a member wants to remove just their guest, I will allow it through `POST /trips/{id}/dropout` with `guest_name` set, keep the member's place, and hand the freed place on by the normal rules. Why: they shouldn't have to lose their own place to change their mind. I'm assuming guests drop out far more often than members want to rebook.

**Client:** Fine.

**8.** 8. When a member who is waiting with a guest wants to remove the guest, I will keep their spot in the queue and make them need one place instead of two. Why: they keep their turn and fit more easily. I'm assuming this is what they would expect.

**Client:** Fine.

**9.** 9. When a member who already has a place asks to add a guest and there is room, I will add the guest without changing the member's place. Why: it needs no queue change when a seat is free. I'm assuming members add guests after signing up fairly often.

**Client:** Fine.

**10.** 10. When a member adds a second guest or names a guest on a trip already holding theirs, I will refuse with a plain message. Why: you said one guest per trip. I'm assuming a second `guest_name` is a mistake or an attempt to bring more people.

**Client:** Fine.

**11.** 11. In the last 24 hours, when a place is free and people are waiting, I will keep it for the waiting list and refuse outsiders who try to sign up, telling them to join the list. Why: otherwise someone who has waited longest loses to a late arrival. I'm assuming people on the list care more about being fair than about filling the seat the fastest way.

**Client:** Fine.

**12.** 12. In the last 24 hours, when someone on the list calls `accept` and there is no free place left, or they aren't on the list, I will refuse with a plain message. Why: someone else was quicker. I'm assuming the front end will show that message kindly.

**Client:** Fine.

**13.** 13. When a waiting member accepts with a guest and only one place is free, I will refuse and keep them on the list. Why: a guest never waits alone and a half-booking would break that rule. I'm assuming they'd rather be told than silently booked without the guest.

**Client:** Don't refuse. If one place is free and only member-plus-guest bookings are waiting, offer it to them one at a time in waiting order, each with `claim_hours` (24 unless changed) to claim it. They can take it without the guest: `POST /trips/{id}/accept` with `{}` gives them a booking with no guest.

**14.** 14. In the last 24 hours, when a place is taken through `accept`, I will email the others waiting that it has gone. Why: they shouldn't keep hoping or ringing. I'm assuming one short email is better than silence.

**Client:** Fine.

**15.** 15. When a trip's date or time changes, I will keep everyone's place and tell everyone going and waiting by email with the new time. Why: dropping people would lose seats and they usually still want to come. I'm assuming most time changes are small and people will drop out themselves if they can't make it.

**Client:** Fine.

**16.** 16. When a trip's start moves, I will recalculate the reminder, and send a fresh one if the old one has already gone out and the trip hasn't started. Why: the first reminder carries the wrong time. I'm assuming people prefer a second email to a wrong time.

**Client:** Fine.

**17.** 17. When a trip's start moves into the last 24 hours or out of it, I will apply the late-window rule from the new time onwards and not undo anything already done. Why: places already handed out were given fairly. I'm assuming such moves are rare.

**Client:** Fine.

**18.** 18. When an organiser changes the title or places, I will email everyone going and waiting about a new title or a changed number of places only if it affects them: a new title goes to everyone signed up, and a change in places goes to nobody unless it moves someone from the list into a place. Why: people don't need to hear about numbers they can't act on. I'm assuming the title change is the only other edit worth an email.

**Client:** Fine.

**19.** 19. When places go up and people are waiting, I will give the new places to the waiting list straight away, in order, by the normal rules. Why: an empty seat is the worst outcome. I'm assuming the organiser raising places wants them filled.

**Client:** Fine.

**20.** 20. When places go down below those taken, I will refuse nobody already going, take no new sign-ups, and when people drop out I will not promote anyone until the trip is under the new number. Why: you said everyone keeps their place and the trip is over-full. I'm assuming the organiser will phone people and fix it.

**Client:** Fine.

**21.** 21. When an organiser edits a trip that has started or been cancelled, I will refuse with a plain message, except that contacts can still be changed. Why: changing a past or dead trip only confuses people. I'm assuming reopening a cancelled trip is not needed, and a new trip can be made instead.

**Client:** Fine.

**22.** 22. When an organiser creates or edits a trip with a start time in the past, no title, or places below 1, I will refuse with a message saying which part is wrong. Why: such trips can't work. I'm assuming trips are always set up before they start.

**Client:** Fine.

**23.** 23. When a request is refused, I will use 400 for bad input, 401 for no or bad login, 403 for not allowed, 404 for not found and 409 for things like a full trip or a started trip, each with a short plain message in the JSON. Why: the people building the screens need to show the message. I'm assuming they will show it as written.

**Client:** A full trip isn't a refusal. The sign-up joins the waiting list and the reply has `waiting: true` and their position.

**24.** 24. When a trip is cancelled, I will refuse any sign-ups, drop-outs and accepts on it with a plain message that it was cancelled, and cancelling twice just succeeds. Why: nothing can change on a dead trip, and a double click shouldn't give an error. I'm assuming no one needs to reopen a cancelled trip.

**Client:** Fine.

**25.** 25. When a trip is cancelled, I will not send reminders for it and I will clear any waiting list's hopes by the single cancellation email. Why: a reminder for a cancelled trip would be confusing. I'm assuming the cancellation email is enough.

**Client:** Fine.

**26.** 26. When an organiser cancels a trip, I will give no reason field and include only the trip name and time in the email. Why: you didn't ask for reasons and the secretary can reword the template. I'm assuming organisers phone people who need more.

**Client:** Fine.

**27.** 27. When a member signs up, drops out or is promoted, I will email them to confirm, and I will also email them when an organiser acts for them. Why: people who phone in or are moved up need to see it in writing. I'm assuming a short confirmation is wanted and not seen as spam.

**Client:** Fine.

**28.** 28. When someone is promoted from the waiting list, the email will say they now have a place and how to drop out. Why: they didn't ask for it at that moment. I'm assuming they might be surprised and need the way out.

**Client:** Fine.

**29.** 29. When a member is added by an organiser, I will email them a welcome message with a login link. Why: otherwise they don't know they're in. I'm assuming organisers add people with their agreement.

**Client:** Fine.

**30.** 30. When an email goes to a member, I will mention only that member's own details and the trip, never other members' names or numbers. Why: phone numbers mustn't get around. I'm assuming nobody needs other members' names in an email.

**Client:** Fine.

**31.** 31. When a member who is removed from the club still has a login session, I will refuse it at once on the next call. Why: switched off means can't get in. I'm assuming that is what removed means for a lost phone case too.

**Client:** Fine.

**32.** 32. When an organiser tries to remove the last organiser, or removes themselves, I will refuse with a plain message. Why: the club must never be left with nobody to run it. I'm assuming other organisers can be removed, including the first one, as long as one remains.

**Client:** Fine.

**33.** 33. When an organiser adds a member with the same address as a removed member, I will refuse and say that member exists but is switched off. Why: their history is kept under that record and a second record would split it. I'm assuming organisers can ask for the record to be switched on again by a developer for now, since you've not asked for it.

**Client:** Fine.

**34.** 34. When someone asks for a new login link while an older one is still valid, I will leave the older one working. Why: members click old emails and mail scanners open links, so cancelling would lock people out. I'm assuming nobody is harmed by two live links.

**Client:** Fine.

**35.** 35. When a member asks to log out, I will give them `POST /logout`, which ends only that session, and organisers can end all of a member's sessions by removing them. Why: a lost phone needs an answer. I'm assuming a lost phone is rare enough that removing and re-adding is not needed.

**Client:** Fine.

**36.** 36. When the login link is wrong, expired or belongs to a removed member, I will refuse with one plain message that doesn't say which. Why: it keeps the club list private. I'm assuming members just ask for a new link.

**Client:** Fine.

**37.** 37. When the limit of 3 links per hour is reached, I will still reply 200 with the same text and send nothing. Why: you said the reply must stay the same. I'm assuming a real member who is blocked can try again in an hour.

**Client:** Fine.

**38.** 38. When there are 200 members to load, I will give organisers only `POST /members` one at a time, with no bulk load. Why: you didn't have a list ready and the contract has one call. I'm assuming whoever loads them can script the calls.

**Client:** Fine.

**39.** 39. When members want to change their own name, phone or email, I will not offer it; only organisers can edit members. Why: an email change would otherwise let someone take over a login. I'm assuming changes are rare and organisers can be asked.

**Client:** Fine.

**40.** 40. When an organiser makes a member an organiser, or the other way, I will allow it for any organiser, and every such change goes in the log. Why: you said any organiser can do anything. I'm assuming the committee trusts all organisers equally.

**Client:** Fine.

**41.** 41. When an organiser goes on a trip, I will count them like any other member for places. Why: nothing says they are special and a free seat counts either way. I'm assuming organisers are ordinary walkers on trips.

**Client:** Fine.

**42.** 42. When a member's phone or email is badly formed, or a name is empty, I will refuse the new member with a message saying which part. Why: a bad email means no login link and no reminders. I'm assuming phone numbers only need to be non-empty text, since members may use any format.

**Client:** Fine.

**43.** 43. When a member asks who else is going, I will show a guest in the going list as "Mary O. + guest" without the guest's name, and organisers see the guest's full name. Why: it shows the places used without exposing a name nobody has agreed to share. I'm assuming guests are happy to be unnamed to other members.

**Client:** Fine.

**44.** 44. When a member without a place views a trip, I will show them only the count going, their own waiting position and nothing else about the others. Why: you said names are only for members who have a place. I'm assuming a waiting member doesn't need more.

**Client:** Fine.

**45.** 45. When a member's place is freed or promoted close to the trip, I will email the trip's contacts when someone drops out or is promoted in the last 24 hours, and when a late place stays unfilled, so they can ring people who don't read email. Why: your worst problem is empty seats. I'm assuming organisers want these emails only in the last 24 hours.

**Client:** Fine.

**46.** 46. When an email fails to send, I will keep it in the failures list, retry it every 10 minutes for up to 3 days, and stop after that. Why: a sign-up must not be lost and endless retries help nobody. I'm assuming a mail outage is over in days.

**Client:** Fine.

**47.** 47. When an email is written to the outbox, I will write it to a temporary file first and rename it, so a reader never sees half a file. Why: the tests and any later mail service read files as they appear. I'm assuming files can be renamed on that disk.

**Client:** Fine.

**48.** 48. When the server restarts, I will keep everything in files under `DATA_DIR`, and write each change whole before replying, so a crash loses nothing that was confirmed. Why: a sign-up must not vanish. I'm assuming 200 members and a few trips need no database.

**Client:** Fine.

**49.** 49. When config values are missing from `config.json`, I will use these defaults: `late_window_hours` 24, `reminder_days` 2, `reminder_hour` 9, `timezone` Europe/London, a guest limit of 1, login link life 7 days, session life 90 days, and a link limit of 3 per hour. Why: the server must start with no setup. I'm assuming these match what you told me, and that a bad value stops the server with a clear message.

**Client:** Fine.

**50.** 50. When the config file changes while the server runs, I will read it again only on restart. Why: it keeps behaviour steady between meetings. I'm assuming committee changes are rare and a restart is acceptable.

**Client:** Fine.

**51.** 51. When the club timezone changes the clocks, I will send the reminder at 09:00 on the local clock on that day, and show all times as 24-hour local time with the date. Why: 9:00 must mean 9:00. I'm assuming members are all in the one place.

**Client:** Fine.

**52.** 52. When `ORGANISER_EMAIL` is set on a later start and that person already exists, I will leave them as they are and not add a second record. Why: restarts must not duplicate people. I'm assuming the setting only matters on the first start.

**Client:** Fine.

**53.** 53. When the server fails with an unexpected error, I will reply 500 with a plain message, write the details to a log file under `DATA_DIR`, and keep running. Why: whoever runs it needs something to look at and the club can't have it go down on one bad request. I'm assuming someone technical checks the log file when told of a problem.

**Client:** Fine.

**54.** 54. When data has to be restored from an older copy, I will not try to repair it, and reminders already marked sent in the copy will be treated as sent. Why: I don't know your backups and guessing could double mail. I'm assuming losing a day of sign-ups is better than sending people repeat mail, and the backup is a copy of the whole `DATA_DIR`.

**Client:** Fine.

**55.** 55. When I build the trip details, I will keep only title, start time and places, with no meeting point, description or end date. Why: you didn't ask and the screens can add them later. I'm assuming a day trip, with the details given by phone or in the title, is what you run now.

**Client:** Fine.

**56.** 56. When a member wants to sign up for trips that overlap or are on the same day, or for many trips, I will allow it with no limit. Why: you gave no rule and members can drop out. I'm assuming people rarely sign up for clashing trips.

**Client:** Fine.

**57.** 57. When a trip needs an emergency contact, medical notes, age checks, payments or no-show records, I will leave all of them out. Why: you haven't asked for them and I'd be guessing at what is kept about people. I'm assuming trips are for adults and the club handles safety in person.

**Client:** Fine.

**58.** 58. When an organiser reads `GET /log`, I will show every sign-up, drop-out, promotion, member change, trip change and cancellation with who did it and when, newest first, and I will keep it for good. Why: disputes can come months later. I'm assuming the log is small enough to keep.

**Client:** Fine.

**59.** 59. When an organiser wants to see past trips, I will accept `?include_past=true` on `GET /trips`, and the list for members still shows cancelled trips marked as such. Why: you said past trips are left out unless asked for. I'm assuming that is the only filter needed.

**Client:** Fine.

**60.** 60. When the late-window email to everyone waiting goes out, I will send it once per freed place, and anyone who is waiting with a guest will be told the place is for one person only if two aren't free. Why: they must know whether accepting will work. I'm assuming repeat emails on a busy day are better than a missed seat.

**Client:** Fine.

# The names a developer sent the client, and what the client said

**1.** Setting: guest_limit lives in DATA_DIR/config.json, takes a whole number 0 or more, and defaults to 1. It is the number of guests a member may bring per trip.

**Client:** Fine.

**2.** Setting: login_link_days lives in DATA_DIR/config.json, takes a whole number of days of 1 or more, and defaults to 7.

**Client:** Fine.

**3.** Setting: session_days lives in DATA_DIR/config.json, takes a whole number of days of 1 or more, and defaults to 90.

**Client:** Fine.

**4.** Setting: login_link_limit_per_hour lives in DATA_DIR/config.json, takes a whole number of 1 or more, and defaults to 3. It is the number of login links per address per hour.

**Client:** Fine.

**5.** Setting: mail_retry_minutes lives in DATA_DIR/config.json, takes a whole number of minutes of 1 or more, and defaults to 10. It is the wait between retries of a failed email.

**Client:** Fine.

**6.** Setting: mail_retry_days lives in DATA_DIR/config.json, takes a whole number of days of 1 or more, and defaults to 3. After that long I stop retrying a failed email.

**Client:** Fine.

**7.** Setting: MAIL_SENDER is an environment variable. The only value I will build is `file`, which writes to DATA_DIR/outbox/, and `file` is the default. Any other value stops the server at start with a message on stderr and a non-zero exit.

**Client:** No. `MAIL_SENDER` should name any importable Python module that has `send(message)`, where `message` is the dict that would have gone to the outbox. When it's set, that module gets every message. When it isn't set, mail is written to the outbox. We'll move to a mail service later and it must plug in without changing anything else.

**8.** Setting: a config.json value of the wrong type or out of range, or a timezone that does not exist, stops the server at start with a message naming the key, on stderr, with a non-zero exit. A missing config.json is the same as an empty one.

**Client:** Fine.

**9.** Setting: unexpected errors are logged to DATA_DIR/error.log, one entry per error with time, request line and traceback.

**Client:** Fine.

**10.** Mail kinds I will use besides `login` and `reminder`: welcome, signup, dropout, promoted, waiting, late_free, late_taken, trip_changed, title_changed, cancelled, organiser_alert and by_organiser. A signup, dropout or waiting-list change an organiser makes for a member is sent with the kind by_organiser.

**Client:** Fine.

**11.** Mail templates: each kind is the file DATA_DIR/templates/<kind>.txt, for example templates/reminder.txt. Line 1 is `Subject: ...`, then a blank line, then the body. A template missing from DATA_DIR is created from my built-in default at start and never overwritten afterwards.

**Client:** The templates go in a `templates/` folder beside `server.py`, not under DATA_DIR. It's one text file per kind of mail, read at start, so the secretary can reword them without touching code.

**12.** Template placeholders are written {name}, {title}, {starts_at}, {link} and {claim_hours}. {starts_at} is shown in the club timezone like `Sat 02 May 2027, 14:30`. An unknown placeholder is left as written.

**Client:** Fine.

**13.** Each outbox file is named <UTC timestamp>-<sequence>.json and holds `to`, `subject`, `body`, `kind`, plus `reply_to` (a list of addresses, empty for login and welcome mail) and `created_at` (ISO 8601 UTC).

**Client:** Fine.

**14.** Endpoint: GET /members, organiser only, returns 200 {"members": [{"id", "email", "name", "phone", "organiser", "active"}]}, including switched-off members with active false.

**Client:** Fine.

**15.** Endpoint: PATCH /members/{id}, organiser only, takes any of name, phone, email and organiser, and returns 200 with the member in the same shape as in GET /members. The same checks as POST /members apply, including unique email and never removing the last organiser.

**Client:** Fine.

**16.** Endpoint: POST /members and PATCH /members reject an email that is not like x@y.z, an empty name, or an empty phone, with 400 and the field named. The stored email is trimmed and lower-cased, and ids are whole numbers.

**Client:** Fine.

**17.** Refusal body: every 4xx and 500 reply is {"error": "<short plain message>"}. Where one input is at fault it also has "field": "<name>", for example {"error": "Title is required", "field": "title"}.

**Client:** The key should be `message`, not `error`, because the screens will show it as it is. It has to be a full plain sentence a member could read, of at least four words, ending with a full stop, with no code names in it. So "Please give the trip a title." rather than "Title is required".

**18.** Login: POST /login/request always replies 200 {"message": "If that address belongs to a member, a login link has been sent."}, whether or not the address is a member and when the limit is reached.

**Client:** Fine.

**19.** Login: a wrong, expired or removed-member token on POST /login gets 401 {"error": "This login link is not valid. Please ask for a new one."}. A missing, unknown, expired or switched-off session on any other call gets 401 with {"error": "Please log in again."}.

**Client:** Put those words under `message`, not `error`. Every refusal carries a `message` a member could read.

**20.** Logout: POST /logout needs a session, has body {} and replies 200 {}. It ends only that session.

**Client:** Fine.

**21.** Replies with no data to return (DELETE /members/{id} and POST /logout) are 200 {}. PATCH /trips/{id} and POST /trips/{id}/cancel reply 200 with the whole trip.

**Client:** Fine.

**22.** Times in replies are ISO 8601 UTC with a Z, like 2027-05-01T08:00:00Z. A starts_at that is not in that form is refused with 400.

**Client:** Fine.

**23.** POST /trips also takes an optional `contacts`, a list of organiser member ids, defaulting to the creating organiser. PATCH /trips/{id} takes `contacts` in the same form, and every id must be an active organiser or the call is refused with 400.

**Client:** Fine.

**24.** Trip, for every caller: besides the contract fields, `cancelled` (true or false) and `my_status`, which is {"status": "going" | "waiting" | "none", "position": n or null, "guest_name": string or null, "offer_expires_at": ISO time or null}. For the signed-in member, places_taken counts members plus guests.

**Client:** Call it `me`, not `my_status`, and it needs `offered` too. So it's `{"status": "going" | "waiting" | "offered" | "none"}`, with `position` when waiting. A member should always be able to see where they stand, including when a place is being held for them.

**25.** Trip, for an organiser: also `contacts`, a list of member ids. Members do not see `contacts`.

**Client:** Fine.

**26.** Trip, for a member who has a place: `going` is a list of strings like "Mary O." or "Mary O. + guest". A member without a place gets no `going` and no `waiting` keys, only places_taken and their own my_status.

**Client:** Make `going` a list of objects rather than plain strings, like `{"name": "Mary O."}`. The rest is right: someone without a place gets no `going` and no `waiting`.

**27.** Trip, for an organiser: each entry in `going` and `waiting` also has `guest_name` (a string or null), as well as member_id, name and phone.

**Client:** Fine.

**28.** GET /trips returns {"trips": [trip, ...]} with upcoming trips soonest first. With ?include_past=true it adds trips that have started, all in start order, soonest first. Cancelled trips are included either way.

**Client:** Fine.

**29.** Signup reply: 200 {"status": "going", "waiting": false} or {"status": "waiting", "waiting": true, "position": n}. When a guest is booked both include "guest_name". A repeat sign-up returns the current state unchanged.

**Client:** Fine.

**30.** Signup body: {} or any of `guest_name` (a non-empty string) and `member_id`. `member_id` is for organisers only, and a member who passes another member's id gets 403.

**Client:** Fine.

**31.** Dropout body: {} or any of `member_id` (organisers only) and `guest_name`. With no `guest_name` the reply is 200 {"status": "out"}. With `guest_name` only the guest is removed, and the reply is the member's state in the same form as a signup reply.

**Client:** Fine.

**32.** Accept: POST /trips/{id}/accept is for members, body {} or {"with_guest": true}. `with_guest` defaults to false, and true needs two free places. The reply is 200 {"status": "going", "waiting": false}.

**Client:** Fine.

**33.** Accept: during the last late_window_hours, accept is allowed for waiting members while a place is free, and an offer made to a member with a guest expires at my_status.offer_expires_at. An accept with no place free, or by someone not waiting, gets 409.

**Client:** The held offer with an expiry, using `claim_hours`, is for before the last 24 hours, when only pairs are waiting. Inside the late window there's no holding: everyone waiting is emailed and the first to accept gets it. A repeat accept by the person who won succeeds and isn't a 409.

**34.** Status codes for the cases the client has not named: 400 for malformed input, 403 for a non-organiser on an organiser call, and 409 for a started trip, a cancelled trip, a second guest, a guest that does not fit, or a duplicate email. A trip or member that does not exist gets 404.

**Client:** Fine.

**35.** GET /log returns 200 {"entries": [{"at", "actor_id", "action", "trip_id", "member_id", "detail"}]}, newest first. `at` is ISO UTC, and trip_id, member_id and detail may be null.

**Client:** Use the names the screens expect: 200 `{"log": [{"at", "by", "action", "member", "trip_id"}]}`. `by` and `member` should be email addresses, not ids, so whoever reads it can see who it was.

**36.** Log actions: login_requested is not logged. The action words are signup, dropout, promoted, guest_added, guest_removed, accepted, trip_created, trip_changed, trip_cancelled, member_added, member_changed and member_removed.

**Client:** Fine.

**37.** GET /mail/failures is for organisers and returns 200 {"failures": [{"to", "subject", "kind", "first_failed_at", "attempts", "last_error", "gave_up"}]}, where gave_up is true once mail_retry_days has passed.

**Client:** Fine.
