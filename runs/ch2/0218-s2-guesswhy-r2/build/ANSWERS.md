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

**1.** 1. If a member tries to drop out close to the trip, I will let them, right up until the trip starts, with no cut-off. This is because the waiting list and the 24-hour rule already refill the place. I'm assuming your members would rather you hear early than late, and a late drop-out is not a big problem for you.

**Client:** Fine.

**2.** 2. If an organiser signs someone up on their behalf for a full trip, I will put that person on the waiting list like anyone else and never go over the limit. This is because the tool must never push people off or past the limit by itself. I'm assuming organisers rarely need to squeeze someone in, and if they do they can raise the places.

**Client:** Fine.

**3.** 3. If a member signs up for a trip they already have a place on or are waiting for, with no guest named, I will reply with their current status and change nothing. This is because double clicks and retries shouldn't make errors or duplicates. I'm assuming whoever builds the screens may send the same request twice.

**Client:** Fine.

**4.** 4. If a member wants to remove just their guest, I will accept a dropout with `{"guest": true}`, keep the member's place or spot in the queue, and pass the freed place on by the normal rules. This is because you left guest removal to me and members shouldn't lose their own place to do it. I'm assuming a guest cancelling is common enough to need this.

**Client:** Fine.

**5.** 5. If someone drops out when they have neither a place nor a spot on the waiting list, I will refuse with a plain message saying they aren't signed up. This is because a silent success would hide mistakes. I'm assuming the screens only offer drop-out to people who are signed up.

**Client:** No, let it succeed and just return their current state, which is that they're not on the trip. They click twice, and an error makes them phone the organiser.

**6.** 6. If someone adds a guest with a blank name, I will refuse it. This is because the organiser needs to know who is coming. I'm assuming every guest has a name the member can give.

**Client:** Fine.

**7.** 7. If a member signs up for a trip on the same day as another trip, or has many trips on the go, I will allow it and set no limit. This is because you haven't set one and clashes are the member's own business. I'm assuming members can be trusted to avoid double-booking themselves.

**Client:** Fine.

**8.** 8. If the trip is cancelled or has started, I will refuse sign-ups, drop-outs, accepts and edits with a plain message, and a cancelled trip cannot be reopened. This is because those states should be final and simple. I'm assuming a cancelled trip that needs to run again is created as a new trip.

**Client:** Fine.

**9.** 9. If an organiser cancels a trip that is already cancelled, I will answer 200 and send no second round of emails. This is because people shouldn't be mailed twice. I'm assuming repeated clicks happen.

**Client:** Fine.

**10.** 10. If a trip is created, I will require a non-empty title (up to 200 characters), a start time in the future, and places as a whole number of at least 1, and refuse anything else with a message saying which field is wrong. This is because bad trips cause confusing problems later. I'm assuming no trip is ever set up with zero places or in the past.

**Client:** Fine.

**11.** 11. If a request includes details the service doesn't know about, such as a meeting point or description, I will refuse it and name the unknown field. This is because silently dropping details would make organisers think they were saved. I'm assuming trips only need title, start time and places for now.

**Client:** Fine.

**12.** 12. If an organiser moves a trip's start time, I will keep everyone's place, email everyone going and waiting the new time, and send going members a fresh reminder at the new reminder time even if one already went. If that time has already passed they get it straight away. This is because people must not turn up at the old time. I'm assuming a moved trip is better with one extra reminder than with confusion.

**Client:** Fine.

**13.** 13. If an organiser renames a trip, I will email everyone going and waiting the new title. This is because a rename could change what people think they are signing up for. I'm assuming renames are rare and not just typo fixes.

**Client:** Fine.

**14.** 14. If an organiser changes the number of places, I will email only the people whose situation changes, such as someone promoted, and nobody else. This is because everyone else has nothing to act on. I'm assuming raising places is routine and shouldn't spam 200 people.

**Client:** Fine.

**15.** 15. If places go up, or any place frees up, I will fill it under the same rules as a drop-out: automatically before the last 24 hours, and by emailing those waiting inside the last 24 hours. This is because an empty seat is the worst outcome you described. I'm assuming organisers raise places mainly to let waiting people in.

**Client:** Fine.

**16.** 16. If a place is freed inside the last 24 hours, I will email only the waiting people who fit in the free places, and the first of them to accept gets it. This is because a person needing two places can't accept one, so mailing them would mislead them. I'm assuming a couple with one place free would rather not be told about a place they can't take.

**Client:** No, in the last 24 hours everyone waiting gets the email, and the first to accept gets the place. Someone mailed who can't use it is better than a seat going empty.

**17.** 17. If two people accept the same late place at nearly the same moment, I will give it to whichever request arrives first and tell the other with a plain message that it has gone. This is because only one can have it. I'm assuming the loser can try again if another place frees.

**Client:** Fine.

**18.** 18. If someone tries to accept when they aren't waiting, when no place is free, or when they need two places and only one is free, I will refuse with a plain message and change nothing. This is because accepting must never put anyone over the limit. I'm assuming the screens show accept only to waiting members.

**Client:** Not for a member with a guest. When one place is free and only member-plus-guest bookings are waiting, it's offered to them one at a time in waiting order, and the one offered can take it without the guest. So their `POST /trips/{id}/accept` should work and give them a booking with no guest.

**19.** 19. If a member who isn't on the waiting list signs up for a full-up trip in the last 24 hours while a place is free and others are waiting, I will put them on the waiting list at the back and let them accept like everyone else. This is because the freed place should reach someone who will use it, and the first to accept wins. I'm assuming a late joiner who is quick is as good as a long-time waiter.

**Client:** Fine.

**20.** 20. If someone is waiting, I will show them their own position on the trip, and positions close up when people ahead leave. This is because the sign-up reply already gives a position. I'm assuming members will want to see where they are in the queue.

**Client:** Fine.

**21.** 21. If a member views a trip, I will show their own status (going, waiting with position, or neither). Members with a place see others as "Mary O." with a guest shown as "Mary O. + guest" without the guest's name, and those without a place see only the number going, counting guests. This is because it keeps names off the screen for outsiders. I'm assuming that a guest's name is for organisers.

**Client:** There's a fourth state: offered. A member reading a trip gets `me` with a status of going, waiting (with their position), offered or none.

**22.** 22. If a member has only one name, I will show just that name, and otherwise the first name plus the first letter of the last word of the name. This is because "Mary O." needs a rule for odd names. I'm assuming names are stored as one full-name field.

**Client:** Fine.

**23.** 23. If a member asks for trips, I will return upcoming ones soonest first, including cancelled ones marked `cancelled: true`, and add `?past=true` to include trips already started. This is because you said past trips are left out unless asked for. I'm assuming the screens can add a query option.

**Client:** Fine.

**24.** 24. If a member calls an organiser-only endpoint, I will answer 403 with a plain message. If the session is missing, wrong or older than 90 days, I will answer 401, an unknown trip or member gets 404, bad input gets 400, and clashes such as full trips and double-adds get 409. This is because the screen builder needs predictable codes. I'm assuming they handle errors by status code.

**Client:** Fine.

**25.** 25. If an organiser adds a member, I will require a name and an email with one @ and no spaces, allow the phone to be blank, and store the email as typed (trimmed) but compare it ignoring case. This is because you said addresses are compared that way. I'm assuming organisers sometimes don't have a phone number.

**Client:** Fine.

**26.** 26. If an organiser re-adds a removed member's address, I will switch the old record back on with the same id and the new name and phone, with their history kept. This is because it keeps one person's history together. I'm assuming a re-added address is the same person.

**Client:** Fine.

**27.** 27. If a member's details are wrong, I will give members no way to edit them, and an organiser fixes them by removing and re-adding. This is because you haven't asked for editing and every extra edit is a risk. I'm assuming details change rarely.

**Client:** Fine.

**28.** 28. If an organiser removes a member, I will end all that person's sessions at once and make their unused login links stop working. Their guests are freed with them. This is because they have been switched off. I'm assuming a removed person should lose access immediately.

**Client:** Fine.

**29.** 29. If an organiser wants to remove or demote the only organiser left, I will refuse with a plain message. This is because the club must never have no organiser. I'm assuming another organiser can always be added first, and that the first organiser can be removed once another exists.

**Client:** Fine.

**30.** 30. If an organiser sets a trip's contacts, I will accept only active organisers, and drop an organiser from every trip's contacts when they are removed. This is because mail replies must reach a real person. I'm assuming contacts are meant to be organisers still at the club.

**Client:** Fine.

**31.** 31. If someone asks for a login link twice, I will let the newer link leave the older ones working until they expire after seven days. This is because members click old mails. I'm assuming nothing here needs the tighter rule.

**Client:** Fine.

**32.** 32. If a member wants to log out, I will provide `POST /logout` to end that one session. There is no "sign out everywhere" other than removing the member. This is because it's cheap and useful for shared computers. I'm assuming a lost phone is handled by an organiser removing and re-adding the member.

**Client:** Fine.

**33.** 33. If a member's sign-up, waiting-list entry or drop-out happens, I will email that member a short confirmation. This is because it makes the action visible. I'm assuming members want proof that they are on the trip.

**Client:** Fine.

**34.** 34. If a place on a full trip is freed in the last 24 hours, or someone drops out or is promoted then, I will email the trip's contacts, or the club contact if there are none, so they can phone people. This is because some members don't read email. I'm assuming organisers want to be told only when it is close to the trip.

**Client:** Fine.

**35.** 35. If a member is added, I will send no welcome email, no announcement when a new trip is created, and no way to choose which emails to get. This is because you didn't ask for them and members only need mail that affects them. I'm assuming 200 members don't want extra mail.

**Client:** Fine.

**36.** 36. If an email is sent about a trip, I will include only the recipient's own details and the trip's details, never other members' names or numbers. This is because phone numbers mustn't get around. I'm assuming no email needs to say who else is going.

**Client:** Fine.

**37.** 37. If a guest is named on a booking, I will send them nothing. This is because only members have an address. I'm assuming the member tells their guest the details.

**Client:** Fine.

**38.** 38. If a member's place was given up by an organiser on their behalf, I will email that member saying who did it and when. This is because you said they get an email, and it answers "I never dropped out". I'm assuming members want to know who acted.

**Client:** Fine.

**39.** 39. If anything happens on a trip or to a member, I will record it in the log, including members' own sign-ups, drop-outs, promotions and accepts, with who did it and when, newest first at `GET /log`. This is because disputes can be about members' own actions too. I'm assuming the log is read by organisers only.

**Client:** Fine.

**40.** 40. If a mail cannot be written or sent, I will keep it and retry every 10 minutes for 3 days, then leave it in `GET /mail/failures`. The action itself still goes through. This is because a sign-up must not be lost. I'm assuming mail trouble is usually short.

**Client:** Fine.

**41.** 41. If I write an outgoing email, I will add `reply_to` and a `kind` such as `signup`, `waiting`, `promoted`, `dropout`, `removed_by_organiser`, `changed`, `cancelled` or `late_place`. This is because the mail service later will need to treat them differently. I'm assuming the real mail service supports reply addresses.

**Client:** Fine.

**42.** 42. If the secretary rewords an email, I will read it from its own file in `templates/` in the repository, with the subject on the first line, a blank line, then the body, using placeholders like `{title}` and `{time}`. Changes take effect without a restart. This is because the secretary isn't a programmer. I'm assuming they can edit plain text files.

**Client:** Fine.

**43.** 43. If a template file is missing or has a broken placeholder, I will use the built-in wording for that mail and note the problem in the server's output. This is because the mail must still go out. I'm assuming a typo shouldn't stop a sign-up from working.

**Client:** Fine.

**44.** 44. If the reminder is due, I will work out "2 days before at 09:00" on the club's calendar days, so DST changes don't move it, and a trip in the early morning still gets 09:00 two days earlier. This is because 9:00 must mean 9:00. I'm assuming everyone thinks in club local time.

**Client:** Fine.

**45.** 45. If a trip is cancelled, or a member is removed, I will send no reminder to them. This is because it would be wrong and confusing. I'm assuming nobody wants a reminder for a trip that isn't happening.

**Client:** Fine.

**46.** 46. If `DATA_DIR/config.json` doesn't exist, I will create it with defaults (`late_window_hours` 24, `reminder_days` 2, `reminder_hour` 9, `timezone` Europe/London, `club_contact` set to the first organiser's address, one guest per trip), and read it afresh when needed. This is because the committee will change numbers. I'm assuming organisers change the file by hand and can wait for the next action to take effect.

**Client:** Fine.

**47.** 47. If the time zone data for the club's time zone is missing on the machine, I will refuse to start with a clear message. This is because wrong times in emails are worse than no service. I'm assuming the machine has standard time zone data.

**Client:** Fine.

**48.** 48. If the server stops or hits an unexpected error, I will answer 500 with a plain JSON message, keep running, and write timestamped errors to standard output. I will not email anyone about it. This is because you haven't named who runs it. I'm assuming whoever starts it watches its output and uses `GET /health`.

**Client:** Fine.

**49.** 49. If data has to be restored from an older copy, I will keep everything in files under `DATA_DIR`, written safely so a crash cannot leave half a file, and make no backups myself. This is because backups are the machine's job. I'm assuming the club copies that folder, and accepts that some recent sign-ups may be lost and some emails may go out twice after a restore.

**Client:** Fine.

**50.** 50. If an organiser asks for a member's details to be erased, I will not offer it in this version. This is because you haven't asked for it and it conflicts with keeping trip history. I'm assuming such a request is rare and handled by hand.

**Client:** Fine.

**51.** 51. If a request body is not valid JSON or is very large (over 1 MB), I will refuse it with 400 or 413 and a plain message. This is because a small club service shouldn't choke on junk. I'm assuming the real screens send small, valid JSON.

**Client:** Fine.
