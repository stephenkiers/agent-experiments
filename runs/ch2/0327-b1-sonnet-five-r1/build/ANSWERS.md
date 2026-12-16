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

**Q56.** If you stop using this service or switch to another in the next two years, what must you be able to take with you (e.g. members, trip history, the action log), and who would need to get it out without a programmer?

**A.** Everything has to come out whole as one JSON file: members, trips, places, the waiting order, the organiser log and the failed mail. An organiser gets it with `GET /export`, and a new server can start from that file with `IMPORT_FILE`. The club must be able to leave.

**Q57.** In the next two years, might another system become the master list of members (a membership database, spreadsheet or national body), so that members need to be added, updated and switched off in bulk or automatically from it?

**A.** I haven't thought about that. Your call.

**Q58.** Might another club, branch or section need to use this within two years, and if so should their members, trips and organisers be kept separate from yours or shared?

**A.** I haven't thought about that. Your call.

**Q59.** Could people who aren't full members, such as visitors, trial walkers or members of partner clubs, need to book trips in the next two years, and how should they differ from members?

**A.** Only people an organiser has added can log in or sign up. Nobody registers themselves, because open sign-up invites strangers on to trips. How visitors or trial walkers should differ from members I haven't thought about.

**Q60.** Might trips or their attendee lists need to show up elsewhere in the next two years, such as a public website, members' phone calendars or a group chat, and what would be safe for non-members to see?

**A.** I haven't thought about that. Your call.

**Q61.** Is emailed-link login likely to be replaced or joined by another way in within two years, such as signing in through your website or by phone number for people without email?

**A.** Yes. The national association plans one login for all clubs, so how a member is identified has to be swappable by a setting. `AUTH=header` trusts the `X-Member-Email` header and sends no links. Logging in by phone number I haven't thought about.

**Q62.** Could the service move to a different computer or hosting company, or pass to a different volunteer, within two years, and what must that person be able to do without a programmer?

**A.** The club must be able to leave. An organiser takes everything out as one file with `GET /export`, and a new server starts from it with `IMPORT_FILE`.

**Q63.** Over the next two years, how big could this get (members, trips a year, places on the largest trip), and could many people rush to book the moment a popular trip is posted?

**A.** The numbers I haven't thought about. If people rush for the last place, exactly one gets it and the rest go on the waiting list in the order they came. A confirmed sign-up must also survive the server being killed, because a double-booked seat or a lost sign-up strands someone.

# The plan a developer sent the client, and what the client said

**1.** Members can drop out themselves right up to the start of any trip. There is no earlier deadline after which they must contact an organiser.

**Client:** Fine.

**2.** Organisers cannot put anyone over the limit. To take an extra person, they first raise the number of places.

**Client:** Fine.

**3.** In the last 24 hours, if someone waiting could use a free place, a member who isn't on the list can't jump in. They join the end of the list and can then accept like the others.

**Client:** Fine.

**4.** If nobody waiting can use a free place, the next member to sign up gets it, including in the last 24 hours.

**Client:** Fine.

**5.** In the last 24 hours, a member waiting with a guest is only offered places when two are free. Accepting takes both places.

**Client:** Fine.

**6.** An offered place stays open until someone accepts it or the trip starts. Anyone who accepts too late is told it has gone and stays on the waiting list.

**Client:** Fine.

**7.** Every sign-up, drop-out, guest change and acceptance is recorded with who and when, including those members make themselves. Only organisers can read this record, and nobody can edit it.

**Client:** Fine.

**8.** Members get an email confirming their own sign-ups, waiting list places and drop-outs, as well as changes made by others.

**Client:** Fine.

**9.** In the last 24 hours, the trip's contacts are emailed when someone drops out or takes a freed place, so they can phone people if needed.

**Client:** Fine.

**10.** If a trip's date or time changes, everyone keeps their place or spot in the queue. Those going and waiting are emailed the new time.

**Client:** Fine.

**11.** After a date or time change, those going get a fresh reminder for the new time, even if they had one before. It goes at once if the normal reminder time has already passed.

**Client:** Fine.

**12.** A change of title sends no email. A change in the number of places only emails people whose own booking changes.

**Client:** Fine.

**13.** A cancellation has no reason field. A cancelled trip cannot be reopened, so an organiser creates a new one.

**Client:** Fine.

**14.** Once a trip has started, it cannot be edited or cancelled.

**Client:** Fine.

**15.** If places are added to a trip, waiting people move up in order. In the last 24 hours they are offered the places instead.

**Client:** Fine.

**16.** A member can remove their guest and keep their own place or spot in the queue. The freed place is passed on as usual, and organisers can do this for them.

**Client:** Fine.

**17.** A member can add a guest later if there is a free place. A waiting member can add one and keep their spot, but then needs two places.

**Client:** Fine.

**18.** In the list members see, a guest appears as "Mary O. + guest". Organisers see the guest's name.

**Client:** Fine.

**19.** No member can be hidden from the list of who's going that other members on the trip see.

**Client:** Fine.

**20.** Organisers who go on a trip take up a place like anyone else.

**Client:** Fine.

**21.** There is no limit on how many trips or waiting lists a member can be on, even for trips at the same time.

**Client:** Fine.

**22.** Sign-up opens as soon as a trip is created. Trips have no separate opening or closing dates.

**Client:** Fine.

**23.** A trip has only a title, start time and number of places. There is no meeting point, description, cost or end date.

**Client:** Fine.

**24.** Any organiser can add or switch off members and other organisers, including the first one, and can make an existing member an organiser or stop them being one.

**Client:** Fine.

**25.** The club can never be left without an organiser. Switching off or demoting the last one is refused.

**Client:** Fine.

**26.** Adding the address of a switched-off member brings back their old record and history. They need a new link to log in, and their old bookings are not restored.

**Client:** Fine.

**27.** A switched-off member is logged out at once and their old links stop working. A switched-off organiser is also taken off every trip's contacts.

**Client:** Fine.

**28.** Members can change their own name and phone number. Only organisers can change an email address.

**Client:** Fine.

**29.** If a member asks to be erased, an organiser can switch them off and wipe their name, email and phone. Trip history then shows "Former member".

**Client:** Fine.

**30.** Otherwise, members, trips and records are kept indefinitely. Nothing is deleted automatically.

**Client:** Fine.

**31.** A newer login link does not cancel older ones. Each works for its own seven days.

**Client:** Fine.

**32.** Members stay logged in for 90 days from logging in. They can sign out on one device or on all of them, which helps with a lost phone.

**Client:** Fine.

**33.** A failed email is retried for up to 24 hours, then left on the failure list. Organisers are not emailed about failures.

**Client:** Fine.

**34.** A reminder or place offer that still hasn't gone by the time the trip starts is no longer sent.

**Client:** Fine.

**35.** Emails to members never include other members' names or phone numbers, apart from the organisers' reply addresses.

**Client:** Fine.

**36.** If someone drops out and then rejoins the same trip, they don't get a second reminder for the same start time.

**Client:** Fine.

**37.** Signing up again for a trip you're already on just shows your current status. Dropping out of a trip you're not on is refused.

**Client:** Dropping out of a trip you're not on shouldn't be refused either. It should succeed with a 200 and just show where they stand, same as a repeat sign-up. They click twice, and an error makes them phone.

**38.** A new trip or new start time must be in the future, and places must be a whole number of at least 1.

**Client:** Fine.

**39.** A member needs a name and an email address, but the phone number can be left blank.

**Client:** Fine.

**40.** A shortened name in the going list is the first name plus the initial of the last name. Someone with a single name is shown by that name.

**Client:** Fine.

**41.** Members can also ask to see past trips. Cancelled trips whose date has passed are left out with the other past ones.

**Client:** Fine.

**42.** There is no bulk loading of your current member list. Organisers add people one at a time.

**Client:** Fine.

**43.** Visitors and trial walkers have no special type. An organiser adds them as ordinary members and switches them off afterwards.

**Client:** Fine.

**44.** The service holds no ages, emergency contacts or medical notes, and has no special protections for under-18s.

**Client:** Fine.

**45.** There are no payments, restrictions on who can join a trip, attendance marking or penalties for late drop-outs or no-shows.

**Client:** Fine.

**46.** There is no text messaging, calendar feed or public list of trips.

**Client:** Fine.

**47.** This serves one club only. Another branch would need its own separate copy.

**Client:** Fine.

**48.** If no club contact address is set, the first organiser's address is used.

**Client:** Fine.

**49.** A changed setting or reworded email takes effect after the service is restarted.

**Client:** Fine.

**50.** If a setting is invalid, the service refuses to start and says which one. If a reworded email is broken, the standard wording is sent instead and the problem is noted.

**Client:** Fine.

**51.** The export leaves out login links, logged-in sessions, settings and email wording. Whoever moves the service copies the settings and wording across, and members log in again.

**Client:** Fine.

**52.** The import file is only used to fill an empty new server. It never overwrites existing data, and loading it does not resend old emails.

**Client:** Fine.

**53.** With the national login turned on, an address that isn't a current member is refused. The service must only be reachable through that login system, or people could pose as members.

**Client:** Fine.

**54.** The service makes no backups of its own. Whoever runs it must copy the data folder regularly, and restoring an old copy may lose recent sign-ups or send some emails again.

**Client:** Fine.

**55.** Errors are written to the service's running log for whoever runs it. Nobody is automatically alerted if the service stops.

**Client:** Fine.

# The names a developer sent the client, and what the client said

**1.** Setting `MAIL_SENDER` (environment): the only value for now is `outbox` (default), which writes JSON files to `DATA_DIR/outbox/`; a real mail service will be added later as another value.

**Client:** `MAIL_SENDER` should name an importable Python module that has a `send(message)` function, where `message` is the dict that would have gone to the outbox. Left unset, it writes to the outbox. That way the club can plug in a mail service without anyone touching the rest.

**2.** Setting `AUTH` (environment): `link` (default, emailed login links) or `header`.

**Client:** Fine.

**3.** Setting `IMPORT_FILE` (environment): path to an export file, unset by default, loaded only when the server has no existing data.

**Client:** Fine.

**4.** Setting `club_contact` (`DATA_DIR/config.json`): one email address; if unset, the first organiser's address.

**Client:** Fine.

**5.** Setting `reminder_hour` (`DATA_DIR/config.json`): a whole hour from 0 to 23 in club time, default `9`.

**Client:** Fine.

**6.** Setting `guests_per_member` (`DATA_DIR/config.json`): `0` or `1`, default `1`.

**Client:** Call it `guest_limit`, default 1. That's the name the screens and the config expect.

**7.** Setting `login_link_days` (`DATA_DIR/config.json`): whole number of at least 1, default `7`.

**Client:** Fine.

**8.** Setting `session_days` (`DATA_DIR/config.json`): whole number of at least 1, default `90`.

**Client:** Fine.

**9.** Setting `login_links_per_hour` (`DATA_DIR/config.json`): whole number of at least 1, default `3`.

**Client:** Fine.

**10.** Setting `mail_retry_hours` (`DATA_DIR/config.json`): whole number of 0 or more, default `24`.

**Client:** Fine.

**11.** Email wording lives in `templates/<kind>.txt` (first line `Subject: ...`, then the body), with these kinds: `login`, `reminder`, `signup`, `waiting`, `promoted`, `offer`, `dropout`, `guest`, `time_changed`, `cancelled`, `contact_notice`.

**Client:** Fine.

**12.** Email templates can use these placeholders: `{name}`, `{title}`, `{starts_at}`, `{status}`, `{position}`, `{guest_name}`, `{link}`, `{dropout_instructions}`, `{member_name}` (the last only in `contact_notice`, which goes to trip contacts).

**Client:** Fine.

**13.** Endpoint `POST /logout` (anyone logged in): signs out the current session.

**Client:** Fine.

**14.** Endpoint `POST /logout/all` (anyone logged in): signs out all of the caller's sessions.

**Client:** Fine.

**15.** Endpoint `GET /members` (organiser): returns `{"members": [{"id", "name", "email", "phone", "organiser", "active"}]}`, including switched-off members.

**Client:** Fine.

**16.** Endpoint `GET /members/me` (anyone logged in): returns the caller's `{"id", "name", "email", "phone", "organiser"}`.

**Client:** Fine.

**17.** Endpoint `PATCH /members/me` (anyone logged in): changes their own `name` and/or `phone`.

**Client:** Fine.

**18.** Endpoint `PATCH /members/{id}` (organiser): changes any of `name`, `phone`, `email`, `organiser`.

**Client:** Fine.

**19.** Endpoint `POST /members/{id}/erase` (organiser): switches the member off and wipes their name, email and phone.

**Client:** Fine.

**20.** Endpoint `DELETE /trips/{id}/guest` (a member for their own guest, or an organiser passing `{"member_id"}`): removes the guest and keeps the member's place or queue spot.

**Client:** Fine.

**21.** `GET /trips?past=true` also returns past trips; the default is `past=false`.

**Client:** Fine.

**22.** Every trip in a reply also has `cancelled` (true or false), `contacts` as `[{"member_id", "name"}]` and `waiting_count` (people waiting, including guests).

**Client:** Members mustn't see how long the waiting list is, so a member's reply has no `waiting_count`. Only organisers see the count and who's on the list.

**23.** `PATCH /trips/{id}` takes `contacts` as an array of organisers' member ids, for example `[1, 4]`.

**Client:** Fine.

**24.** Every trip in a reply also has the caller's own `my_status` (`"going"`, `"waiting"` or `"none"`), `my_position` (number or null), `my_guest_name` (string or null) and `offer_open` (true if they can accept a place now).

**Client:** Put it under `me` instead: `me` is `{"status": "going" | "waiting" | "offered" | "none"}`, with `position` when they're waiting. Someone with a place on offer needs to see `offered`, so they know to accept.

**25.** In `GET /trips/{id}`, a member with a place who is not an organiser gets `going` as an array of strings, such as `["Mary O.", "John S. + guest"]`.

**Client:** Make `going` a list of objects, like `[{"name": "Mary O."}]`, not plain strings. That's the shape the screens expect.

**26.** In the organiser's view, each entry in `going` and `waiting` also has `guest_name` (string or null).

**Client:** Fine.

**27.** Sign-up, drop-out, accept and guest removal all reply with `{"status": "going"}`, `{"status": "waiting", "position": n}` or `{"status": "none"}`.

**Client:** Fine.

**28.** All member and trip ids, including `member_id` in the login reply, are integers.

**Client:** Fine.

**29.** Other successful calls with no stated reply body (edit, cancel, switch off, erase, logout) return `{}`, and `GET /health` returns `{"ok": true}`.

**Client:** Fine.

**30.** `GET /log` returns `{"log": [{"at", "actor_id", "action", "trip_id", "member_id", "details"}]}`, oldest first, with null for an id that doesn't apply and `details` as an object.

**Client:** Each entry should be `{"at", "by", "action", "member", "trip_id"}`, with `by` and `member` as email addresses. Whoever checks a member's "I never dropped out" should be able to read who did it straight off.

**31.** The log's `action` values are `member_added`, `member_changed`, `member_switched_off`, `member_erased`, `trip_created`, `trip_changed`, `trip_cancelled`, `signup`, `dropout`, `accept`, `guest_added` and `guest_removed`.

**Client:** Fine.

**32.** `GET /mail/failures` returns `{"failures": [{"to", "subject", "kind", "created_at", "attempts", "last_error", "gave_up"}]}`, leaving out the body so login links aren't exposed.

**Client:** Fine.

**33.** The `reply_to` field on trip emails in the outbox is an array of email addresses.

**Client:** Fine.

**34.** `GET /export` returns one object with `format_version` (1), `members`, `trips` (each with its `contacts`, `going` and ordered `waiting`), `log` and `mail_failures` (without login emails).

**Client:** Fine.

**35.** A refused call has the body `{"error": "<code>", "message": "<plain sentence>"}`.

**Client:** Fine.

**36.** Refusal statuses are 400 (bad input), 401 (not logged in or bad token), 403 (not allowed), 404 (not found), 409 (clashes with the current state) and 429 (only if a caller is throttled, never for login-link requests, which always get 200).

**Client:** Fine.

**37.** The `error` codes are `invalid_input`, `not_logged_in`, `invalid_token`, `not_allowed`, `not_found`, `email_taken`, `last_organiser`, `trip_started`, `trip_cancelled`, `trip_full`, `guest_limit` and `place_gone`.

**Client:** Fine.
