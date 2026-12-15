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

**1.** 1. If a member asks for a login link and has been removed or was never added, I will give the same reply and send nothing, because the club doesn't want strangers learning who is a member. This assumes nobody at the club needs a hint that a link was refused.

**Client:** Fine.

**2.** 2. If someone asks for a fourth login link within an hour, I will still give the normal reply but send no mail, because a different reply would reveal the limit. This assumes real members rarely need more than three links an hour.

**Client:** Fine.

**3.** 3. If a login link is wrong or older than seven days, or a session is missing, unknown or older than 90 days, I will refuse with a plain message saying to ask for a new link, because people will mostly be on a phone and need to know what to do next. This assumes members can find their email again.

**Client:** Fine.

**4.** 4. If a member asks for a newer login link, I will leave older ones working until they expire, because people often click the older email. This assumes a leaked old link is not a worry for this club.

**Client:** Fine.

**5.** 5. If a member wants to sign out, I will add a way to end just that session, because a lost phone is a real case. This assumes a signed-out phone is enough and nobody needs 'sign out everywhere' yet.

**Client:** Fine.

**6.** 6. If an organiser adds a member, I will email them a short welcome saying they can ask for a login link, because new members otherwise don't know they've been added. This assumes the welcome email is wanted.

**Client:** Fine.

**7.** 7. If an organiser adds a member whose address matches a removed member (ignoring case and spaces), I will switch the old record back on with the new details and keep its history, because it is the same person. This assumes the same address means the same person.

**Client:** Fine.

**8.** 8. If a member's details need changing, I will let organisers change a member's name, phone, email and organiser status, and members cannot change their own, because the email is how they log in and phone numbers matter to the club. This assumes organisers will handle the few change requests.

**Client:** Fine.

**9.** 9. If an organiser tries to remove or demote the last organiser, I will refuse with a plain message, because the club must always have someone who can run it. This assumes any organiser may remove or demote another, including the first.

**Client:** Fine.

**10.** 10. If the server starts with no ORGANISER_EMAIL, I will refuse to start and say why, because nobody could then log in to manage anything. This assumes the person running it would rather see the error than a silent, unusable club.

**Client:** Fine.

**11.** 11. If an organiser sets up a trip, I will need only a title, start time and number of places, and I will not store meeting point, description, cost or similar, because those were not asked for. This assumes the screens or the organisers can put such details in the title for now.

**Client:** Fine.

**12.** 12. If a trip is created or edited with an empty title, a start time in the past, or places that are not a whole number of at least 1, I will refuse with a message saying which field is wrong, because those make a trip meaningless. This assumes no trip is ever meant to start with zero places.

**Client:** Fine.

**13.** 13. If someone wants to sign up, I will let them as soon as the trip exists and until it starts, with no opening or closing date, because the club only gave a start deadline. This assumes organisers create trips when they are ready to take bookings.

**Client:** Fine.

**14.** 14. If a member signs up for many trips, including ones on the same day, I will not limit them, because nobody asked for a limit. This assumes members can judge their own diaries.

**Client:** Fine.

**15.** 15. If members drop out, I will let them do so any time until the trip starts, because the late-window rule already handles late drop-outs by emailing everyone waiting. This assumes the club would rather know late than stop people telling them.

**Client:** Fine.

**16.** 16. If a member who is already going or waiting signs up again without a guest, I will reply with their current status and change nothing, because double-taps happen. This assumes a repeat tap is never a request for a second place.

**Client:** Fine.

**17.** 17. If a member who is not signed up or waiting drops out, I will reply 200 and change nothing, because the end result is what they wanted. This assumes a harmless repeat is better than an error.

**Client:** Fine.

**18.** 18. If a member drops out while bringing a guest, I will remove both, because a guest cannot come alone. This assumes guests only ever come with the member who named them.

**Client:** Fine.

**19.** 19. If a member wants to remove just their guest, I will let them do that with a drop-out that says guest only, and they keep their own place or queue spot, because partners sometimes cancel. This assumes that is the only way a guest is removed.

**Client:** Fine.

**20.** 20. If a freed place cannot be given to the first waiting person because they need two, I will keep their position as first in line and show it unchanged, because they have not lost their turn. This assumes members understand a skipped turn is not a demotion.

**Client:** Fine.

**21.** 21. If someone on the waiting list is promoted, I will email them straight away saying they have a place and how to drop out, because the client wants a freed place to reach someone. This assumes they will read it.

**Client:** Fine.

**22.** 22. If an organiser raises the number of places, I will fill the new places from the waiting list by the same rules as any freed place, because an empty seat is the worst outcome. This assumes organisers raise places to let more people in.

**Client:** Fine.

**23.** 23. If a trip is over-full after places are cut, I will give nobody a place from the waiting list until it is back under the limit, because the club said the tool never removes anyone. This assumes organisers will contact people themselves.

**Client:** Fine.

**24.** 24. If a place frees up within the last 24 hours, I will email everyone waiting whose booking fits and the first to accept gets it, because that is what the client asked for. This assumes a person with a guest only gets the offer if both would fit.

**Client:** No, in the last 24 hours everyone waiting gets the email, not just those whose booking fits. The first to accept with `POST /trips/{id}/accept` gets it.

**25.** 25. If someone tries to accept a place that has already gone, or is not on the waiting list, or the trip has started, I will refuse with a plain message saying why, because the first to accept wins. This assumes people understand they may just have been slower.

**Client:** Fine.

**26.** 26. If a place is free in the last 24 hours and people are waiting, I will keep it for the waiting list, and a member not on it who tries to sign up is refused with a message saying places are being offered to the waiting list, because it would be unfair to jump the queue. This assumes the waiting members will take it up.

**Client:** Fine.

**27.** 27. If the 24-hour window passes with people still waiting and a place free, I will leave it open to those waiting until the trip starts, because they were already told. This assumes nobody needs a second chaser.

**Client:** The offer does stay open until the trip starts, but if the place is still empty a set number of hours before the start, the trip's organisers get an email. That's the `empty_place_alert_hours` setting, 6 unless it's changed.

**28.** 28. If an organiser signs a member up for a full trip, I will put that member on the waiting list as usual and not go over the limit, because the client has not agreed to override places. This assumes organisers can raise the places if they want someone on regardless.

**Client:** Fine.

**29.** 29. If an organiser signs up or drops out someone else, I will email that member saying who did it, because the client wants them told. This assumes the member's address works even when they usually phone.

**Client:** Fine.

**30.** 30. If someone who is not an organiser passes another member's id when signing up or dropping out, I will refuse with a 403, because only organisers can act for others. This assumes members never need to act for each other.

**Client:** Fine.

**31.** 31. If an organiser signs up or drops out someone on behalf, I will write it into the log marked as done by the organiser, because disputes need to show who did what. This assumes the organiser's own login is the proof of who they are.

**Client:** Fine.

**32.** 32. If a member signs up, drops out or is promoted, I will also record it in the log, not only organiser actions, because 'I never dropped out' needs the member's own actions to check. This assumes recording members' actions is acceptable to them.

**Client:** Fine.

**33.** 33. If an organiser reads the log, I will show newest first with who, what, which trip or member, and when, and allow filtering by trip, because disputes are usually about one trip. This assumes the log never needs deleting.

**Client:** Fine.

**34.** 34. If a member signs up, joins the waiting list or drops out, I will email them to confirm, because they will want proof it worked. This assumes members are happy to get these confirmations and cannot switch them off.

**Client:** Fine.

**35.** 35. If a member tries to add a guest later to a full trip, I will refuse with a plain message and leave their booking as it was, because the client wants that. This assumes they can sign up again later if a place frees.

**Client:** Fine.

**36.** 36. If a member's trip has a guest, I will count the guest as a place in the places taken, because the client said guests take a place. This assumes there is one guest at most.

**Client:** Fine.

**37.** 37. If a member is going and a second sign-up names a guest, I will add the guest when a place is free and keep the member's place, because they should not lose it. This assumes members won't mind the reply showing the guest.

**Client:** Fine.

**38.** 38. If a member is going on a trip, I will show them the others going as first name and last initial, with a guest shown as 'Mary O. + guest' without the guest's name, because guests' names are not the club's to share. This assumes organisers will still see the guest's name.

**Client:** Fine.

**39.** 39. If a member is not going, I will show only the number going and their own status, including their waiting position, because that is all they need. This assumes nobody should see who is on the waiting list.

**Client:** Fine.

**40.** 40. If an organiser opens a trip, I will show full names, phone numbers and any guest name for those going and waiting, because organisers run the trip. This assumes every organiser may see everyone's phone number.

**Client:** Fine.

**41.** 41. If a member has no first name or last name on file, I will show whatever they have, without an initial, because I will not invent one. This assumes most members have both.

**Client:** Fine.

**42.** 42. If an organiser changes the time or title or number of places, I will email everyone going and waiting about what changed and the new time, because the trip is not what they signed up for. This assumes no one needs to reconfirm.

**Client:** Fine.

**43.** 43. If an organiser changes the start time, I will let everyone keep their place and send a fresh reminder at the new reminder time if that is still ahead, even if one went before, because the old reminder had the wrong time. This assumes the change email is enough if that time has already passed.

**Client:** Fine.

**44.** 44. If an organiser changes a trip that has started or been cancelled, I will refuse with a plain message, and a cancelled trip cannot be reopened, because it is too late to change it. This assumes the club would create a new trip instead.

**Client:** Fine.

**45.** 45. If an organiser cancels a trip, I will let them add an optional reason, include it in the email, and keep the trip listed as cancelled, because people want to know why. This assumes cancelling twice only repeats nothing.

**Client:** Fine.

**46.** 46. If a trip is cancelled, I will refuse sign-ups, drop-outs and accepts with a message that it is cancelled, and send no reminder, because there is no trip to join. This assumes the cancellation email has told everyone.

**Client:** Fine.

**47.** 47. If a member is removed from the club, I will end their sessions and login links at once, take them (and any guest) off their future trips and waiting lists, and remove them from trip contacts, because they should no longer have access. This assumes places freed go to the waiting list as usual.

**Client:** Fine.

**48.** 48. If a trip has no contacts left, I will use the club_contact for replies, because someone must get them. This assumes club_contact is set, and if not I will refuse to start.

**Client:** Using `club_contact` when no contacts are left is right, but every key in `config.json` is optional. Don't refuse to start just because `club_contact` isn't set.

**49.** 49. If a trip's contacts are set, I will accept only current organisers, because contacts have to be able to act. This assumes an organiser can be added as a contact on any trip.

**Client:** Fine.

**50.** 50. If someone drops out or is promoted in the last 24 hours, I will email the trip's contacts, because they may need to phone someone. This assumes earlier changes don't need an email to organisers.

**Client:** Fine.

**51.** 51. If a reminder is due for someone who dropped out and came back, I will send only one reminder per person per trip, because the client said once. This assumes they would not want another.

**Client:** Fine.

**52.** 52. If a trip is created, or someone gets a place, less than two days before the start, I will send the reminder straight away once, because the normal time has gone. This assumes that is what 'straight away' means for late bookings.

**Client:** Fine.

**53.** 53. If I cannot send an email, I will keep the action, list the failed mail for organisers, and retry every 15 minutes for 48 hours, because sign-ups must not be lost. This assumes two days of trying is enough before a person phones.

**Client:** Fine.

**54.** 54. If emails are shown with times, I will write them like 'Saturday 1 May 2027 at 09:00' in the club timezone, because the client wants 24-hour clock times. This assumes English wording is fine.

**Client:** Fine.

**55.** 55. If emails mention people, I will name only the recipient and the trip, never other members or phone numbers, because the client wants phone numbers kept private. This assumes members get no list of who else is going by email.

**Client:** Fine.

**56.** 56. If a template file is missing or has a typo in a placeholder, I will use built-in wording and note it in the server log, because mail must still go out. This assumes the secretary edits only the wording and keeps the placeholders in curly brackets.

**Client:** Fine.

**57.** 57. If config.json is missing, I will create it with the defaults named by the client, and read it again on each use so changes apply without a restart, because the committee will adjust numbers. This assumes a mistyped value stops the server starting with a clear message.

**Client:** Read `DATA_DIR/config.json` once at start, not on each use. A restart picks up the committee's changes.

**58.** 58. If the server restarts, I will keep everything in files under DATA_DIR written safely, and remember which reminders and emails have gone, so none repeats, because the client wants each once. This assumes the club does its own backups and that restoring an old copy may repeat emails.

**Client:** Fine.

**59.** 59. If something is refused, I will give a 400, 401, 403, 404 or 409 with a JSON body holding a plain English message, because the screens will show it. This assumes the front-end will display the message as it is.

**Client:** Fine.

**60.** 60. If the server hits an error or a problem, I will write it to a log file in DATA_DIR and answer 500 without losing data, because someone at the club must be able to find out what happened. This assumes whoever runs it will look at the log.

**Client:** Fine.
