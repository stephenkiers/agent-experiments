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

**1.** 1. When a member wants to drop out, I will let them do it any time until the trip starts and set no earlier cutoff. A freed place then reaches someone waiting as early as possible. This assumes members would rather drop out themselves than phone, and that the 24-hour rule already covers late drop-outs.

**Client:** Fine.

**2.** 2. When an organiser signs someone up on a full trip, I will put that person on the waiting list like anyone else, with no way to go over the limit. Otherwise a trip could go over by accident, and you said the tool never removes people. This assumes organisers who want an extra place will raise the places on the trip.

**Client:** Fine.

**3.** 3. When someone asks to join a trip, I will store and show only title, start time, places and contacts, with no meeting point, description or cost. You gave me no other fields. This assumes those details are shared elsewhere for now and can be added later.

**Client:** Fine.

**4.** 4. When a trip is created, I will open sign-up straight away and close it at the start, with no opening or closing dates. That is the simplest rule and it matches what you told me. This assumes every trip follows the same rule.

**Client:** Fine.

**5.** 5. When a member is already on other trips, including ones at the same time, I will allow any number of sign-ups and waiting lists. A limit would turn people away without a reason you have given. This assumes members can judge their own diaries.

**Client:** Fine.

**6.** 6. When a trip's start time changes, I will let everyone keep their place and email everyone going or waiting the new time. Making people confirm again risks empty seats. This assumes people who can't make the new time will drop out themselves.

**Client:** Fine.

**7.** 7. When a trip's start time changes after its reminder has gone out, I will send those going one fresh reminder for the new time, and none if the trip has been cancelled. People plan around the time in the last reminder. This assumes one extra reminder is better than someone turning up at the old time.

**Client:** Fine.

**8.** 8. When a title or the number of places changes, I will email everyone going and waiting what changed. People should hear changes that affect them. This assumes an extra email is better than a surprise.

**Client:** Fine.

**9.** 9. When places go up on a trip, I will give the new places to people waiting under the usual rules and email them. A free place should not sit empty. This assumes organisers raise places when they want more people to come.

**Client:** Fine.

**10.** 10. When an organiser cancels a trip, I will accept an optional reason and include it in the cancellation email if given. People ask why, and a reason saves phone calls. This assumes organisers will usually give a short reason.

**Client:** Fine.

**11.** 11. When a trip has been cancelled or has started, I will refuse edits to it with a plain message, and cancelled trips cannot be reopened. Changing a trip people have already acted on causes confusion. This assumes an organiser would create a new trip instead.

**Client:** Fine.

**12.** 12. When an organiser tries to remove or demote the last organiser, I will refuse with a plain message, including when they try it on themselves. The club must never be left with nobody in charge. This assumes any organiser may remove or demote another, including the first.

**Client:** Fine.

**13.** 13. When a member is removed, I will drop them from every trip's contacts and invalidate their sessions and login links at once. A switched-off person should not keep access. This assumes you would not want a removed person to keep any access.

**Client:** Fine.

**14.** 14. When an organiser adds a member whose address belongs to a removed member, I will switch the old record back on with the same id, keep its history and clear its old bookings. History stays in one place. This assumes the same address means the same person.

**Client:** Fine.

**15.** 15. When a member asks for a new login link, I will leave earlier unexpired links working until their seven days run out. Members click old emails. This assumes two valid links for one person is not a risk.

**Client:** Fine.

**16.** 16. When a login link has expired or is unknown, I will refuse with a plain message saying to ask for a new link. People need to know what to do next. This assumes members can get a new link themselves.

**Client:** Fine.

**17.** 17. When a member wants to sign out, for example after losing a phone, I will provide POST /logout that ends that session. A lost phone should be able to be signed out. This assumes it is enough to end one session at a time, since removal ends all of them.

**Client:** Fine.

**18.** 18. When members want to change their own name, phone or email, I will not let them, and only organisers can change member details. Contact details feed the phone list and login, so they should not change unnoticed. This assumes members will ask an organiser.

**Client:** Fine.

**19.** 19. When the club has its 200 members to load, I will have organisers add them one at a time with the existing call, with no bulk import. You gave me no list and bulk loading is a one-off. This assumes someone is willing to add members one by one.

**Client:** Fine.

**20.** 20. When an organiser goes on a trip, I will count them against the places like any other member. Their seat is as real as anyone's. This assumes organisers are not extra to the headcount.

**Client:** Fine.

**21.** 21. When a member signs up, waits, or drops out, I will email them a confirmation. They should see in writing what the system did for them. This assumes members like having a record in their inbox.

**Client:** Fine.

**22.** 22. When an organiser adds a member or a new trip is created, I will send no email. Nobody asked for it, and a welcome would be the first email for 200 people at once. This assumes organisers tell members in person.

**Client:** Fine.

**23.** 23. When emails go out, I will include only the recipient's own details and the trip, never other members' names or numbers. Phone numbers must not get around. This assumes members never need other people's details from an email.

**Client:** Fine.

**24.** 24. When members want to choose which emails they receive, I will not offer opt-outs. All mail is about their own bookings. This assumes nobody needs to switch off mail about their own trips.

**Client:** Fine.

**25.** 25. When a place is freed or a guest changes things in the last 24 hours, I will email the trip's contacts what happened. Some members phone and may not read email, so an organiser may need to call them. This assumes contacts would rather have an email than miss a late change.

**Client:** Fine.

**26.** 26. When a place is free in the last 24 hours and someone waiting could fit in it, I will refuse a new sign-up from anyone else with a plain message saying it is being offered to those waiting. The place is meant for those already in line. This assumes a member who is not waiting would rather know than be quietly queued.

**Client:** Fine.

**27.** 27. When a place is free in the last 24 hours and nobody waiting could fit in it, I will let a new member take it directly. An empty seat is the worst outcome. This assumes nobody minds taking a place that nobody ahead could use.

**Client:** Fine.

**28.** 28. When a waiting member accepts a late place, I will move them to going and take them off the waiting list. If someone else already took it, or there is not room for them and their guest, I will refuse with a plain message and leave their waiting spot. The first to accept gets it. This assumes people understand a first-come offer can run out.

**Client:** Fine.

**29.** 29. When a waiting member's guest means they need two places, I will keep their original place in line while they are passed over. Their turn should not be lost. This assumes the next person who fits taking the place is acceptable.

**Client:** Fine.

**30.** 30. When a member signs up twice for the same trip without a guest, I will reply with their current status and change nothing. Double clicks are common. This assumes a repeat call is a mistake and not a new request.

**Client:** Fine.

**31.** 31. When a member who is going signs up again with a guest and there is room, I will add the guest and keep their place. A guest should not cost someone their seat. This assumes members add guests after booking.

**Client:** Fine.

**32.** 32. When a member who is waiting signs up again with a guest, I will add the guest to their waiting entry and keep their position. Losing their spot would be unfair. This assumes they now need two places before promotion.

**Client:** No. If the trip is full, adding a guest is refused with a plain message and their booking stays as it was. That includes a member who is waiting, because the trip is full. A guest never waits alone.

**33.** 33. When a member wants to remove just their guest, I will accept a dropout with guest set to true, keep the member's place and pass the freed place on by the usual rules. A member should not have to give up their own place. This assumes guests are removed this way and not by dropping out entirely.

**Client:** Fine.

**34.** 34. When a member drops out, I will remove their guest as well. A guest cannot come alone. This assumes guests only come with a member.

**Client:** Fine.

**35.** 35. When a member who isn't on a trip drops out, I will reply 200 and change nothing. The result is what they wanted. This assumes a repeat or stray drop-out is not an error worth refusing.

**Client:** Fine.

**36.** 36. When another member sees the going list, I will show a guest as the member's name followed by "+ guest", with no guest name. Guests are not members and details should be limited. This assumes members don't need to know guests' names.

**Client:** Fine.

**37.** 37. When a member's name is one word, I will show it as it is, with no initial. There is nothing to shorten. This assumes most members have a first and last name.

**Client:** Fine.

**38.** 38. When a member asks about a trip, I will show whether they are going or waiting, their place in the queue and whether it has been cancelled, alongside the usual fields. The screens need to know their own status. This assumes members only see their own queue position.

**Client:** Fine.

**39.** 39. When the trip list is asked for, I will leave out trips that have started unless include_past=true is given. Cancelled trips that are still upcoming stay listed. Your answer was upcoming first, and this gives the screens a simple way to ask. This assumes past trips are rarely needed.

**Client:** Fine.

**40.** 40. When a trip is over-full, I will count places_taken as everyone going including guests, which can exceed places, and give no promotions until it drops below. The tool does not remove anyone. This assumes organisers sort out the numbers.

**Client:** Fine.

**41.** 41. When someone sends a new or changed trip, I will refuse a title that is empty, places that are not a whole number of at least 1, or a start time in the past, with a plain message. Bad data would cause confusion later. This assumes organisers want to be told rather than have it fixed silently.

**Client:** Fine.

**42.** 42. When a call is refused, I will return 400 for bad input, 401 for no or expired session, 403 for not allowed, 404 for not found and 409 for a conflict, with a short message in JSON. The screens need to tell what went wrong. This assumes the other developer will show the message to people.

**Client:** The codes are fine, but the `message` mustn't be short or technical. It has to be a full plain sentence that a member could read, because the screens will show it as it is.

**43.** 43. When a member tries to act for someone else by passing member_id, I will refuse with 403. Only organisers may do that. This assumes members should never act for each other.

**Client:** Fine.

**44.** 44. When mail fails to send, I will retry three times, five minutes apart, then keep it on the failures list. You said how long was my call. This assumes brief outages are the usual cause.

**Client:** Fine.

**45.** 45. When the log is read, I will also record members' own sign-ups, drop-outs and automatic promotions, marking automatic ones as done by the system. Disputes like "I never dropped out" need the whole picture. This assumes a fuller log is better than a partial one.

**Client:** Fine.

**46.** 46. When members' details or trip history have been switched off, I will keep them indefinitely and have no automatic deletion. You want the trip history. This assumes erasure requests are handled by hand for now.

**Client:** Fine.

**47.** 47. When a member signs up, I will check no age, membership or experience rules and ask for no emergency contact or medical notes. You gave none. This assumes members are adults and the club handles safety information separately.

**Client:** Fine.

**48.** 48. When the server handles requests, I will process them one at a time. Two people cannot take the last place together. This assumes 200 members is small enough that this is fast.

**Client:** Fine.

**49.** 49. When the config file is missing, I will create it with defaults on first start and read it each time a value is needed. A bad config stops the server with a clear message instead of guessing. Committee changes should take effect without code changes. This assumes whoever edits it will restart or fix a mistake promptly.

**Client:** Fine.

**50.** 50. When the secretary edits a template, I will read it freshly for each email, take the first line as the subject, and leave unknown placeholders blank. Rewording should not need a restart or break sending. This assumes they will keep the placeholders they need.

**Client:** Fine.

**51.** 51. When something goes wrong in the server, I will write errors to a log file in DATA_DIR and send nobody an alert. Nobody told me who runs it. This assumes whoever runs it can look at the file when told something is wrong.

**Client:** Fine.

**52.** 52. When data is saved, I will write it so a crash cannot leave half a file, and I will leave backups to the machine's owner. Restoring an older copy may lose recent sign-ups or resend emails. This assumes the club accepts that risk for now.

**Client:** Fine.

**53.** 53. When the clock file is missing or unreadable, I will fall back to the machine's own time. The service should keep working. This assumes the machine clock is right.

**Client:** Fine.

# The names a developer sent the client, and what the client said

**1.** Setting: all numbers live in DATA_DIR/config.json, created with the defaults below on first start if missing and read afresh each time a value is needed. A bad value stops the server at start with a clear message.

**Client:** Fine.

**2.** Setting: config.json key `late_window_hours`, whole number, default 24 (the key name is already yours; the default is the one you gave).

**Client:** Fine.

**3.** Setting: config.json key `reminder_days`, whole number of days of at least 0, default 2; key `reminder_hour`, whole number 0 to 23 in club time, default 9.

**Client:** Fine.

**4.** Setting: config.json key `timezone`, an IANA zone name, default "Europe/London".

**Client:** Fine.

**5.** Setting: config.json key `club_contact`, an email address string, default is the ORGANISER_EMAIL value.

**Client:** Fine.

**6.** Setting: config.json key `guests_per_member`, whole number, default 1 (the most guests one member may bring on one trip).

**Client:** Call it `guest_limit`, default 1. That's the name the screens and settings expect.

**7.** Setting: config.json key `login_link_days`, whole number of days, default 7; key `session_days`, whole number of days, default 90.

**Client:** Fine.

**8.** Setting: config.json key `login_links_per_hour`, whole number, default 3 (per address, counting non-members).

**Client:** Fine.

**9.** Setting: config.json keys `mail_retries`, whole number, default 3, and `mail_retry_minutes`, whole number, default 5.

**Client:** Fine.

**10.** Setting: environment variable `MAIL_SENDER`, default "file" (writes JSON files to DATA_DIR/outbox/). "file" is the only value for now; any other value stops the server at start with a clear message.

**Client:** No. `MAIL_SENDER` should name an importable Python module that has `send(message)`, where `message` is the dict that would have gone to the outbox. If it isn't set, mail is written to the outbox. The club will move to a mail service later, and it has to be swappable without touching the rest.

**11.** Setting: errors are written to the file DATA_DIR/server.log, with no setting to change that.

**Client:** Fine.

**12.** Templates: files in the `templates/` folder in the repository root, one per mail kind, named `<kind>.txt`, using the mail kind words in the next statements. The first line is the subject and the rest is the body.

**Client:** Fine.

**13.** Templates: placeholders are written {name} and replaced from the table below. Unknown placeholders become empty. The names are {member_name}, {trip_title}, {trip_start}, {guest_name}, {position}, {reason}, {changes}, {link}.

**Client:** Fine.

**14.** Mail kinds besides login and reminder: "signup" (going confirmation), "waiting" (put on the waiting list), "dropout", "promotion" (a freed place given automatically), "late_place" (a place is offered to everyone waiting in the late window), "trip_changed", "trip_cancelled", "contact_notice" (to the trip's contacts about a late change), "organiser_action" (member told that an organiser signed them up or dropped them out).

**Client:** Fine.

**15.** Mail files: besides to, subject, body and kind, each also has `reply_to`, a list of addresses (the trip's contacts, or club_contact if none are left), and is present only for trip mail.

**Client:** Every mail file should carry `reply_to`, not just trip mail. For trip mail it lists the trip's contacts, and otherwise, or if no contacts are left, it's the `club_contact`. They reply to emails and a person must get it.

**16.** Mail: times in mail are written in club time as `YYYY-MM-DD HH:MM` in 24-hour form.

**Client:** Fine.

**17.** Refusal body: every refused call returns JSON `{"message": "<one full plain sentence a member could read>"}` and nothing else.

**Client:** Fine.

**18.** Refusal statuses: 400 bad input, 401 missing or expired session, 403 not allowed, 404 not found, 409 conflict, as you agreed. A login request never fails on account of the address or the rate limit and always gets the 200 below.

**Client:** Fine.

**19.** Reply of `POST /login/request`: 200 `{}` whether or not the address is a member or the rate limit applies.

**Client:** Fine.

**20.** Reply of `POST /logout` (any logged-in user, ends only the calling session): 200 `{}`.

**Client:** Fine.

**21.** New endpoint `GET /members`: organiser only, 200 `{"members": [{"id", "name", "email", "phone", "organiser", "active"}]}`, including switched-off members with `active: false`.

**Client:** Fine.

**22.** New endpoint `PATCH /members/{id}`: organiser only, body any of `name`, `phone`, `email`, `organiser` (true or false), reply 200 `{}`. This is how a member is demoted or promoted, and how details change.

**Client:** Fine.

**23.** Reply of `DELETE /members/{id}` and of `PATCH /trips/{id}`, `POST /trips/{id}/cancel`, `POST /trips/{id}/dropout`: 200 `{}`.

**Client:** Fine.

**24.** Body of `POST /trips`: `title`, `starts_at`, `places`, and optional `contacts`, a list of organiser member ids that defaults to the creator. `PATCH /trips/{id}` also accepts `contacts` in this form.

**Client:** Fine.

**25.** Body of `POST /trips/{id}/cancel`: optional `{"reason": "<text>"}`.

**Client:** Fine.

**26.** Body of `POST /trips/{id}/signup`: `{}` or any of `guest_name` (a non-empty string) and `member_id` (organiser only). The reply on a waiting list is `{"status": "waiting", "position": n}` and on a place `{"status": "going"}`, as in the contract.

**Client:** Fine.

**27.** Body of `POST /trips/{id}/dropout`: `{}` or any of `member_id` (organiser only) and `guest: true` (remove only the guest).

**Client:** Fine.

**28.** `POST /trips/{id}/accept`: member only, body `{}`, reply 200 `{"status": "going"}`. It can be called only by someone on the waiting list during the late window.

**Client:** Fine.

**29.** Fields on a trip wherever it is returned, in addition to the contract's: `cancelled` (true or false), `contacts` (list of `{"member_id", "name"}`), and `started` (true or false).

**Client:** Fine.

**30.** Extra trip fields for the logged-in member asking: `my_status` ("going", "waiting" or "none"), `my_position` (a number, present only when waiting) and `my_guest` (the guest's name or null).

**Client:** Put it in one field called `me`: `{"status": ...}`, with `position` added when they're waiting. Status can be "going", "waiting", "offered" or "none", so a member can see where they stand, including when a place has been offered to them.

**31.** Trip as seen by a member who has a place: also `going`, a list of strings such as "Mary O." (the first name and the initial of the last, "Mary O. + guest" when the member has a guest, a one-word name as it is). A member without a place gets no `going` key, only `places_taken`.

**Client:** Make `going` a list of objects like `{"name": "Mary O."}` rather than bare strings. The rest of it is fine.

**32.** Trip as seen by an organiser: each entry in `going` and `waiting` also has `guest_name` (string or null), besides member_id, name and phone.

**Client:** Fine.

**33.** Times in replies and in the log are ISO 8601 UTC with a Z, like `2027-05-01T08:00:00Z`. Ids are whole numbers.

**Client:** Fine.

**34.** Reply of `GET /log`: organiser only, 200 `{"entries": [...]}` oldest first, each `{"at", "actor", "action", "trip_id", "member_id", "detail"}`. `actor` is the acting member's id, or "system" for automatic acts, and `trip_id` or `member_id` is null when it does not apply.

**Client:** Call the list `log`, not `entries`. Each entry has `at`, `by`, `action`, `member` and `trip_id`, and `by` and `member` are email addresses rather than ids. Then someone checking "I never dropped out" can read it straight off.

**35.** Log `action` words: "signup", "waiting", "dropout", "promotion", "accept", "guest_added", "guest_removed", "trip_created", "trip_changed", "trip_cancelled", "member_added", "member_changed", "member_removed", "member_restored".

**Client:** Fine.

**36.** Reply of `GET /mail/failures`: organiser only, 200 `{"failures": [{"to", "subject", "body", "kind", "failed_at", "attempts"}]}`.

**Client:** Fine.
