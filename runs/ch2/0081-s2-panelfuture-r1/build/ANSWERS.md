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

**Q56.** Over the next two years, might people who aren't members (prospective members on a taster walk, or guests from another club) need to book places in their own right, and must that be possible without rebuilding?

**A.** Only people an organiser has added as members can log in or sign up, and nobody registers themselves, because open sign-up invites strangers on to trips. Whether that changes in the next two years I haven't thought about. Your call.

**Q57.** Might another club or a separate branch or section want to share this service, with its own members, trips and organisers kept apart, or will it only ever be this one club?

**A.** I haven't thought about that. Your call.

**Q58.** Is there another system it's likely to need to connect to, such as a membership database or spreadsheet that decides who's a current member, the club website, or members' phone calendars?

**A.** The national association plans one login for all clubs, so how a member is identified has to be swappable by a setting. `AUTH=header` should trust the `X-Member-Email` header and send no links. Anything else I haven't thought about.

**Q59.** Who will look after the server if you or the current volunteers move on, and is it likely to move to a different machine or hosting company, where the new setup must carry over all the data and settings?

**A.** Who looks after it I haven't thought about. Your call. For a move, an organiser can take everything out as one JSON file with `GET /export`, and a new server started with `IMPORT_FILE` and an empty `DATA_DIR` picks it all up. The settings live in `DATA_DIR/config.json`.

**Q60.** If the club stopped using this or switched to another tool, what would you need to take with you (for example members, trips and history as spreadsheet files)?

**A.** Everything, as one JSON file from `GET /export`: members, trips, places, waiting order, the organiser log and failed mail, because the club must be able to leave. Spreadsheet files I haven't thought about. Your call.

**Q61.** Do you expect the club to grow or get much busier in the next two years, say beyond 500 members or with popular trips that many people rush to book the moment they open?

**A.** How big we'll get I haven't thought about. But when people rush, two asking for the last place at once must never both get it. Exactly one does, the rest wait in the order they arrived, and a confirmed sign-up survives the server being killed.

**Q62.** Might you want regular or repeating walks, such as a weekly Sunday walk, set up in one go within the next two years, or will each trip always be a one-off?

**A.** I haven't thought about that. Your call.

**Q63.** Is there anything outside the club's control that you know is coming and could change how this must work, such as new rules from an insurer or a national walking body about who may attend or what records you keep?

**A.** The national association plans one login for all clubs, so how a member is identified has to be swappable by a setting, `AUTH=header`. Insurers or rules about records I haven't thought about.

# The plan a developer sent the client, and what the client said

**1.** Members can drop out by themselves right up to the moment a trip starts, with no earlier deadline on any trip.

**Client:** Fine.

**2.** In the last 24 hours, a free place can be taken by any member who signs up first, even if they weren't already waiting and others are.

**Client:** Fine.

**3.** In the last 24 hours, only waiting members who would fit are emailed about a free place, so someone with a guest hears only when there is room for two.

**Client:** No. In the last 24 hours everyone waiting is emailed, pairs included, and the first to accept with `POST /trips/{id}/accept` gets it.

**4.** In the last 24 hours, a waiting member with a guest who wants to take a single place must first remove the guest.

**Client:** No, they don't have to remove the guest first. Accepting with `POST /trips/{id}/accept` gives them the place without the guest.

**5.** When a trip starts, the waiting list closes: nobody can accept a place any more, and no email is sent to those still waiting.

**Client:** Fine.

**6.** An organiser signing someone up cannot go over the limit, so to squeeze someone in they must first raise the number of places.

**Client:** Fine.

**7.** Organisers who go on a trip sign up like anyone else and take up a place.

**Client:** Fine.

**8.** There is no limit on how many trips or waiting lists a member can be on, even for trips at the same time.

**Client:** Fine.

**9.** Sign-up opens as soon as a trip is created, with no separate opening or closing date and no email announcing the new trip.

**Client:** Fine.

**10.** A trip has only a title, start time, number of places and contacts, with no description, meeting point, cost or end date.

**Client:** Fine.

**11.** If a trip's date or time changes, everyone keeps their place or spot in the queue and is emailed the new time, including those waiting.

**Client:** Fine.

**12.** If a trip moves after its reminder has gone, those with a place get a new reminder 2 days before the new time, or straight away if that has passed.

**Client:** Fine.

**13.** Changing only a trip's title or number of places emails nobody, apart from anyone who gets a place or is offered one as a result.

**Client:** Fine.

**14.** Cancelling a trip asks for no reason, and a cancelled trip cannot be reopened or edited, so you would create it again.

**Client:** Fine.

**15.** Members get a confirmation email when they sign up, join the waiting list, drop out, or add or remove a guest themselves.

**Client:** Fine.

**16.** If someone drops out in the last 24 hours, the trip's contacts are emailed so they can phone anyone who might miss the news.

**Client:** Fine.

**17.** Organisers get no other emails about sign-ups, drop-outs, people moving up or mail that failed.

**Client:** Fine.

**18.** A member removes a guest by signing up again with an empty guest name, keeping their own place or spot in the queue.

**Client:** Fine.

**19.** A member who already has a place can add a guest whenever a seat is free, even if a waiting pair is being passed over because only one seat is free.

**Client:** Fine.

**20.** A member on the waiting list can add or remove a guest without losing their spot, and gets a place at once if the change means they now fit.

**Client:** Fine.

**21.** In the list members see, someone bringing a guest appears as "Mary O. + guest", while organisers also see the guest's name.

**Client:** Fine.

**22.** Every member with a place appears in the list other members with a place can see, with no option to be hidden.

**Client:** Fine.

**23.** Signing up twice changes nothing and simply tells the member where they already stand, unless the guest details are different.

**Client:** Fine.

**24.** Once a trip has started, nobody, organisers included, can edit it, cancel it or change who was on it.

**Client:** Fine.

**25.** A trip cannot be created or moved to a time that has already passed, or be given fewer than 1 place.

**Client:** Fine.

**26.** Any organiser can add or remove any member or organiser, including the first one, but removing or demoting the last organiser is refused.

**Client:** Fine.

**27.** Organisers can correct a member's name, phone number or email, or make them an organiser or stop them being one, but members cannot edit their own details.

**Client:** Fine.

**28.** Adding a removed member's email address again switches their old record back on, with its history, but does not restore the trip places they lost.

**Client:** Fine.

**29.** A removed organiser is also taken off every trip's contacts.

**Client:** Fine.

**30.** The first organiser is shown by their email address until someone enters their name, and restarting the server never brings them back once removed.

**Client:** Fine.

**31.** Member details and trip history are kept indefinitely, with no automatic deletion and no tool for erasing one person's details on request.

**Client:** Fine.

**32.** The log also records members' own sign-ups, drop-outs, guest changes and accepted places, plus automatic moves from the waiting list.

**Client:** Fine.

**33.** Asking for a new login link does not cancel earlier ones, which keep working for their seven days.

**Client:** Fine.

**34.** A member can log out of all their devices at once, and an organiser can do it for them if a phone is lost.

**Client:** Fine.

**35.** Staying logged in lasts 90 days from the day of login, however often the service is used.

**Client:** Fine.

**36.** The 200 members are added one at a time, as there is no bulk upload from a spreadsheet.

**Client:** Fine.

**37.** No emergency contacts, medical notes or ages are collected, and there are no special protections for under-18s.

**Client:** Fine.

**38.** There are no payments, membership or experience restrictions, attendance records or penalties for late drop-outs.

**Client:** Fine.

**39.** There are no repeating walks, text messages or separate branches, and every trip follows the same rules.

**Client:** Fine.

**40.** No email is sent to someone just because they have been added as a member.

**Client:** Fine.

**41.** Emails about a trip never include phone numbers or other members' names, only the recipient's own booking, any guest and the trip details.

**Client:** Fine.

**42.** A failed email is retried automatically for up to 24 hours and then stays on the failures list, except that an expired or out-of-date message is not sent.

**Client:** Fine.

**43.** Nobody is alerted if the server stops or hits errors; it only writes them to its screen output for whoever runs it to check.

**Client:** Fine.

**44.** The service makes no backups of its own, so restoring yesterday's copy would lose later changes and might send some emails again.

**Client:** Fine.

**45.** The export includes phone numbers and can be taken by any organiser, but it leaves out logins, so everyone needs a new link after a move.

**Client:** Fine.

**46.** Everything can be taken out only as the single export file, not as spreadsheets.

**Client:** Fine.

**47.** If the settings file is missing, the server creates one with the standard values, and any change to it takes effect after a restart.

**Client:** Fine.

**48.** If the club later uses the national association's login, anyone it identifies who is not a current member here is still refused.

**Client:** Fine.
