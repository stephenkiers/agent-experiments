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

**1.** 1. In the last 24 hours, if people are waiting and a place is free, a member who isn't on the list can't take it straight away. They join the end of the list, are told about the free place, and can then accept it like anyone else waiting.

**Client:** Fine.

**2.** 2. There is no drop-out deadline. Members can drop themselves out right up to the start, and the same applies to every trip.

**Client:** Fine.

**3.** 3. Organisers can't put anyone over the limit. On a full trip, a member they sign up goes on the waiting list, and the organiser must raise the number of places to fit them in.

**Client:** Fine.

**4.** 4. If a trip's date or time changes, everyone keeps their place or spot in the queue without confirming again. Those going and waiting are emailed the old and new times.

**Client:** Fine.

**5.** 5. If a trip moves after its reminder has gone, those going get a new reminder for the new time, 2 days before it, or straight away if that moment has passed.

**Client:** Fine.

**6.** 6. Changing only a trip's title sends no email. Changing the number of places emails only people whose own booking changes, or who are offered a late place.

**Client:** Fine.

**7.** 7. A trip's organiser contacts are emailed when someone drops out, or a guest is removed, in the last 24 hours. The email names the member and says whether a place is now free, so a contact can phone people waiting. It contains no phone numbers.

**Client:** Fine.

**8.** 8. Organisers get no email about other drop-outs, people moving up, or mail that fails to send.

**Client:** Fine.

**9.** 9. Members get an email confirming their own sign-up, joining the waiting list, drop-out or guest change.

**Client:** Fine.

**10.** 10. A new member gets a welcome email explaining how to ask for a login link. Nobody is emailed when a new trip is added, and members can't choose which emails they receive.

**Client:** Fine.

**11.** 11. In the list members see, a guest appears as "Mary O. + guest", without the guest's name. Organisers see the guest's name next to the member who brought them.

**Client:** Fine.

**12.** 12. An organiser can mark a member as hidden, for example after a harassment concern. Other members then don't see that person or their guest in the going list, but they still count towards the places and organisers still see them.

**Client:** Fine.

**13.** 13. A member can remove their guest and keep their own place or spot in the queue. Dropping out themselves always takes their guest off too.

**Client:** Fine.

**14.** 14. Signing up again with a different guest name replaces the guest's name. Signing up again without a guest name changes nothing and doesn't remove the guest.

**Client:** Fine.

**15.** 15. In the last 24 hours, a free place is kept for the waiting list: someone already going can't use it to add a guest while others are waiting.

**Client:** Fine.

**16.** 16. In the last 24 hours, only waiting people whose whole booking fits are emailed about a free place. A member waiting with a guest can remove the guest and then accept a single place.

**Client:** No. In the last 24 hours everyone waiting is emailed, and the first to accept with `POST /trips/{id}/accept` gets it. Someone moved up that late may never see it, so the offer goes to all of them.

**17.** 17. A late free place stays open until someone accepts it or the trip starts. Anyone who tries after it has gone is told it was taken and keeps their spot in the queue. Each time another place frees up, those who can fit are emailed again.

**Client:** Yes, it stays open until the trip starts. But if the place is still empty a set number of hours before the start, the trip's contacts are emailed. That's `empty_place_alert_hours` in the config, 6 unless changed. And as soon as someone takes it, everyone else who was offered it gets an email saying it's gone.

**18.** 18. Dropping out and signing up again puts you at the back of the queue. If you get a place again after having had a reminder, you get the reminder again.

**Client:** Fine.

**19.** 19. Organisers take up places like anyone else.

**Client:** Fine.

**20.** 20. Members can sign up as soon as a trip is created. There are no opening or closing dates.

**Client:** Fine.

**21.** 21. There is no limit on how many trips or waiting lists a member can be on, even for trips on the same day or at overlapping times.

**Client:** Fine.

**22.** 22. No trip is restricted by paid-up membership, experience or age, and there are no payments or deposits.

**Client:** Fine.

**23.** 23. A trip holds only its title, start time, number of places and organiser contacts. There is no meeting point, description, cost or end date, and all trips follow the same rules.

**Client:** Fine.

**24.** 24. No emergency contacts, medical notes or ages are collected, and there are no special protections for under-18s.

**Client:** Fine.

**25.** 25. Who actually turned up isn't recorded, and late drop-outs and no-shows carry no penalty.

**Client:** Fine.

**26.** 26. After a trip has started it can't be edited or cancelled. A cancelled trip can't be edited or reopened, and nobody can sign up, drop out or accept a place on it, so you would create a new trip instead.

**Client:** Fine.

**27.** 27. An organiser can give a reason when cancelling, but doesn't have to. If given, it is included in the email.

**Client:** Fine.

**28.** 28. Any organiser can add or remove members and other organisers, including the first one, and can give or take away organiser rights. Nothing is reserved for one person.

**Client:** Fine.

**29.** 29. The last remaining organiser can't be removed or lose organiser rights.

**Client:** Fine.

**30.** 30. Only organisers can change a member's name, phone number, email address or hidden mark. Members can't edit their own details.

**Client:** Fine.

**31.** 31. Adding someone with the address of a removed member brings their old record and history back, with the new details. It doesn't restore their old places.

**Client:** Fine.

**32.** 32. Records, past attendance lists and the history log are kept indefinitely. Nothing is deleted automatically.

**Client:** Fine.

**33.** 33. If a removed member asks to be erased, an organiser can wipe their name, email, phone and any guest names. Past trips and the log then show an anonymous former member.

**Client:** Fine.

**34.** 34. The history log also records members' own sign-ups, drop-outs, accepted places and guest changes, and automatic moves off the waiting list. Only organisers can read it.

**Client:** Fine.

**35.** 35. There is no bulk import of your existing list. Organisers add members one at a time.

**Client:** Fine.

**36.** 36. A name and a valid email address are required for a member, and the phone number is optional. You'll need to add the first organiser's name and phone after setup.

**Client:** Fine.

**37.** 37. Asking for a new login link doesn't cancel older ones. Removing a member or changing their email address cancels their old links.

**Client:** Fine.

**38.** 38. Members can log out on one device or sign out everywhere. Signing out everywhere also cancels unused login links, and an organiser can do it for a member who has lost a phone.

**Client:** Fine.

**39.** 39. The limit of 3 login links counts over any rolling 60 minutes.

**Client:** Fine.

**40.** 40. Signing up twice doesn't create a second booking or send another email. Dropping out of a trip you aren't on is refused with a plain message.

**Client:** Dropping out of a trip you aren't on shouldn't be refused. It should succeed and give back where they stand now. They click twice, and an error makes them phone.

**41.** 41. A trip needs a title, at least 1 place and a start time in the future. A change that would move the start into the past is refused.

**Client:** Fine.

**42.** 42. Only organisers can be trip contacts. Someone who is removed or stops being an organiser is taken off every contact list.

**Client:** Fine.

**43.** 43. The trip list includes a cancelled trip only until its start time, unless past trips are asked for.

**Client:** Fine.

**44.** 44. A member's view of a trip also shows whether they are going or waiting, their place in the queue, and whether there is a late place they can accept.

**Client:** Fine.

**45.** 45. A failed email is retried at growing intervals, at most an hour apart, for up to 24 hours. It then stays on the failures list and nobody is alerted.

**Client:** Fine.

**46.** 46. An email that is out of date is not retried: a reminder or late-place offer after the trip has started or been cancelled, or a login link that has expired.

**Client:** Fine.

**47.** 47. The reminder for a member with a guest goes to the member only and mentions the guest. It tells them to drop out by logging in, or to reply to the email if they can't.

**Client:** Fine.

**48.** 48. Trip details sent to the screens give the start in club time as well as in the standard format the screens can calculate with.

**Client:** Fine.

**49.** 49. The settings file is created with the agreed values on first start, and changes to it take effect after a restart. A setting that makes no sense stops the service from starting, with a message saying which one.

**Client:** Fine.

**50.** 50. Until you set a club contact address, the first organiser's email address is used.

**Client:** Fine.

**51.** 51. The secretary's wording changes apply to the next email without a restart. If a wording file is missing or broken, the built-in wording is used so the email still goes.

**Client:** Fine.

**52.** 52. Errors are written to a log file in the data folder. Nobody is emailed if the service stops, so whoever runs it needs to check that it is up.

**Client:** Fine.

**53.** 53. The service makes no backups of its own. Whoever runs it should copy the data folder daily; restoring yesterday's copy loses later changes and may send some emails again.

**Client:** Fine.
