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

**Q56.** Over the next two years, might this need to serve more than your own members, such as a second club or section sharing it, visitors from other clubs on trips, or a much bigger membership after a merger?

**A.** I haven't thought about that. Your call.

**Q57.** Is the member list likely to be managed somewhere else, such as a membership or subscription system or a national body's database, that this service would need to take members from or stay in step with?

**A.** I haven't thought about that. Your call.

**Q58.** Besides the screens being built and the future mail service, is there anything you expect to connect to this, such as your public website listing trips, members' phone calendars or a phone app?

**A.** I haven't thought about that. Your call.

**Q59.** Who is likely to be running this in two years, and what must a non-programmer be able to do themselves if the person who set it up has left?

**A.** Who'll be running it I haven't thought about. Your call. The one thing a non-programmer must manage is rewording the emails: the secretary will want to, so each kind of mail is its own text file in a `templates/` folder. Ask me about specifics.

**Q60.** If the club moved to another booking system or stopped using this one, what would you need to be able to take with you, and in what form (for example spreadsheets of members and trip history)?

**A.** Everything, whole, so the club can leave. An organiser takes it all out as one JSON file with `GET /export`, and a new server started with `IMPORT_FILE` comes up the same. Spreadsheets I haven't thought about. Your call.

**Q61.** Could your insurer, a parent body or data protection duties require something of these records within two years, such as proof of who attended, signed waivers, or deleting old data on a schedule?

**A.** I haven't thought about that. Your call.

# The plan a developer sent the client, and what the client said

**1.** A member can drop out at any point before the trip starts, including in the last 24 hours, with no need to contact an organiser and no penalty.

**Client:** Fine.

**2.** In the last 24 hours, a member who isn't yet waiting and signs up while a freed place is unclaimed and others are waiting joins the end of the list. They are told about the free place too and can accept it, so it goes to whoever accepts first.

**Client:** Fine.

**3.** When someone drops out in the last 24 hours, the trip's contacts are emailed the person's name and how many are waiting, so they can phone people who may miss the email. Organisers get no email about earlier drop-outs or people moving up.

**Client:** Fine.

**4.** A free place offered in the last 24 hours stays open until someone takes it or the trip starts. Anyone who tries after it has gone is told it has been taken and stays on the waiting list.

**Client:** Fine.

**5.** In the last 24 hours, a waiting member with a guest is only told about free places, and can only accept, when there are two.

**Client:** No. In the last 24 hours everyone waiting is emailed about a freed place, including members with a guest, and the first to accept with `POST /trips/{id}/accept` gets it.

**6.** For a member who phones, an organiser can accept a late free place for them.

**Client:** Fine.

**7.** An organiser signing someone up for a full trip can't go over the limit: the person goes on the waiting list. To fit them in, the organiser first raises the number of places, which gives the new places to those already waiting first.

**Client:** Fine.

**8.** When an organiser adds places to a trip, waiting members move up straight away and are emailed. In the last 24 hours they are instead told about the free places and have to accept.

**Client:** Fine.

**9.** If a trip's date or time changes, everyone keeps their place or spot in the queue without confirming, and everyone going or waiting is emailed the old and new times.

**Client:** Fine.

**10.** If a trip is moved after its reminder has gone, those going get a new reminder 2 days before the new date, or straight away if that time has already passed.

**Client:** Fine.

**11.** Changing a trip's title sends no email. Changing the number of places emails only the people who get a place or are offered one because of it.

**Client:** Fine.

**12.** An organiser may give a reason when cancelling a trip, and if given it goes in the cancellation email. A reason isn't required.

**Client:** Fine.

**13.** A member can remove their guest and keep their own place or spot in the queue, by signing up again with an empty guest name. A freed place is passed on as usual.

**Client:** Fine.

**14.** A waiting member can add a guest and keep their spot in the queue, after which the two move up only together.

**Client:** No. Someone who is waiting is on a full trip, so adding a guest is refused with a plain message and their booking stays exactly as it was. A guest never waits alone.

**15.** Signing up again with a different guest name changes the guest's name. Signing up again with no mention of a guest changes nothing.

**Client:** Fine.

**16.** When a member drops out or leaves the waiting list, their guest goes too. If they sign up again later, they join as a new sign-up with no old spot kept.

**Client:** Fine.

**17.** In the list of who's going that members see, a guest appears as "Mary O. + guest", without the guest's name. Organisers see the guest's name.

**Client:** Fine.

**18.** No member can be hidden from the list of who's going that other members with a place see.

**Client:** Fine.

**19.** Members get an email confirming their own sign-up, joining the waiting list, or drop-out, as well as changes made by others.

**Client:** Fine.

**20.** A newly added member gets a welcome email explaining how to ask for a login link. No email goes out when a new trip opens, and members can't switch any emails off.

**Client:** Fine.

**21.** Emails to ordinary members never include other members' names or phone numbers, apart from the trip contacts' reply addresses.

**Client:** Fine.

**22.** Organisers who go on a trip take up places and join the waiting list like anyone else.

**Client:** Fine.

**23.** Members can sign up as soon as a trip is created. Trips have no separate opening or closing date for sign-ups.

**Client:** Fine.

**24.** There is no limit on how many trips or waiting lists a member can be on, even for trips on the same day.

**Client:** Fine.

**25.** A trip has only a title, start time and number of places, plus its contacts: no meeting point, description, cost or end date.

**Client:** Fine.

**26.** Every member can sign up for every trip: there are no checks on paid-up membership, experience or age, and no payments.

**Client:** Fine.

**27.** No ages, emergency contacts or medical notes are collected, and there is no special handling for under-18s.

**Client:** Fine.

**28.** Attendance and no-shows aren't recorded, and nobody is penalised or blocked for dropping out late.

**Client:** Fine.

**29.** Once a trip has started, organisers can no longer change or cancel it.

**Client:** Fine.

**30.** A cancelled trip can't be reopened or changed. To run it after all, an organiser creates a new trip and members sign up again.

**Client:** Fine.

**31.** A new trip, or a new date for a trip, must be in the future. A trip needs a title and at least one place, and anything else is refused with a plain message saying why.

**Client:** Fine.

**32.** Any organiser can add or remove members and make or unmake organisers, including the first organiser. Nothing is reserved for one person.

**Client:** Fine.

**33.** Removing or demoting the only remaining organiser is refused. Someone who stops being an organiser is also taken off every trip's contacts.

**Client:** Fine.

**34.** Organisers can correct a member's name, phone number and email address. Members can't change their own details.

**Client:** Fine.

**35.** Adding a removed member's email address again switches their old record back on, with its history. Their old places and waiting list spots don't come back.

**Client:** Fine.

**36.** If someone asks to be erased, an organiser can wipe the name, phone number and email of a removed member. Past trips and the history then show "former member".

**Client:** Fine.

**37.** Apart from that erasure, nothing is ever deleted automatically, including old attendance lists.

**Client:** Fine.

**38.** Asking for a new login link doesn't cancel older ones: each works for its full seven days unless the member is removed.

**Client:** Fine.

**39.** A member can sign themselves out on all their devices at once, and an organiser can do it for them if a phone is lost.

**Client:** Fine.

**40.** The 90 days of staying logged in count from when the member logged in, even if they use the service every day.

**Client:** Fine.

**41.** The history also records members' own sign-ups, drop-outs and accepted places, and automatic moves off the waiting list, so a disputed drop-out can be checked. Only organisers can read it.

**Client:** Fine.

**42.** An email that fails is tried again every 15 minutes for 24 hours, then left on the failures list. Nobody is emailed about the failure, so organisers need to check that list.

**Client:** Fine.

**43.** A reminder that couldn't go out before the trip started, because the server was down, is not sent afterwards.

**Client:** Fine.

**44.** Members are added one at a time, with no loading of a spreadsheet. A name and email address are required and a phone number is optional.

**Client:** Fine.

**45.** The take-everything-away file includes members, trips, history, unsent mail, settings and reworded emails, but not logins, so everyone asks for a new link after a move.

**Client:** Fine.

**46.** Loading that file only works on a new, empty server. A server that already has data ignores it, so nothing gets overwritten.

**Client:** Fine.

**47.** There is no separate spreadsheet download of members or trip history.

**Client:** Fine.

**48.** Changes to reworded emails take effect from the next email, without restarting. If a reworded file is missing or broken, the original wording is sent so the email still goes.

**Client:** Fine.

**49.** A change to the club settings takes effect when the server is restarted. If a setting is unreadable or makes no sense, the server won't start and says which one is wrong.

**Client:** Fine.

**50.** Whoever runs the server finds errors in a log file on the machine. No alert is sent if it stops.

**Client:** Fine.

**51.** The service makes no backups of its own: someone needs to copy its data folder. After restoring an older copy, recent sign-ups are lost and some emails may be sent twice.

**Client:** Fine.

**52.** The service is for this one club only, with no link to an outside membership system, public website, calendar, phone app or text messages.

**Client:** Fine.

# The names a developer sent the client, and what the client said

**1.** Setting, environment `MAIL_SENDER`: the only value at launch is `outbox` (the default), which writes JSON files to `DATA_DIR/outbox/`. Any other value stops the server at start with a message naming the setting.

**Client:** No. `MAIL_SENDER` should name any importable Python module that has `send(message)`, and that module gets every message instead of the outbox. The club will move to a mail service later, and that should need only a setting, not a code change. Leaving it unset keeps the outbox.

**2.** Setting, `DATA_DIR/config.json` `reminder_hour`: a whole number from 0 to 23, read as that hour in club time, default `9`.

**Client:** Fine.

**3.** Setting, `DATA_DIR/config.json` `club_contact`: one email address as a string. If unset, it is the `ORGANISER_EMAIL` address.

**Client:** Fine.

**4.** Setting, `DATA_DIR/config.json` `login_link_days`: a whole number of 1 or more, default `7`.

**Client:** Fine.

**5.** Setting, `DATA_DIR/config.json` `login_links_per_hour`: a whole number of 1 or more, default `3`.

**Client:** Fine.

**6.** Setting, `DATA_DIR/config.json` `session_days`: a whole number of 1 or more, default `90`.

**Client:** Fine.

**7.** Setting, `DATA_DIR/config.json` `guests_per_member`: `0` or `1`, default `1`.

**Client:** Call that setting `guest_limit` in `config.json`, default 1. That's the name the screens expect.

**8.** Setting, `DATA_DIR/config.json` `mail_retry_minutes`: a whole number of 1 or more, default `15`.

**Client:** Fine.

**9.** Setting, `DATA_DIR/config.json` `mail_retry_hours`: a whole number of 0 or more, default `24`.

**Client:** Fine.

**10.** Email wording lives in `templates/` as `login.txt`, `welcome.txt`, `reminder.txt`, `going.txt`, `waiting.txt`, `dropped.txt`, `free_place.txt`, `time_changed.txt`, `cancelled.txt` and `late_dropout.txt`. Each file's name without `.txt` is that email's `kind`.

**Client:** Fine.

**11.** Each template's first line is `Subject: ...`, followed by a blank line and the body. Placeholders are written like `{name}`, `{title}` and `{starts_at}`.

**Client:** Fine.

**12.** Server errors are written to the file `DATA_DIR/server.log`.

**Client:** Fine.

**13.** New endpoint `GET /members`, organisers only: returns 200 `{"members": [{"id", "name", "email", "phone", "organiser", "active"}]}`, including removed members.

**Client:** Fine.

**14.** New endpoint `PATCH /members/{id}`, organisers only: takes any of `name`, `email`, `phone` and `organiser`, and returns 200 `{}`.

**Client:** Fine.

**15.** New endpoint `POST /members/{id}/erase`, organisers only, for removed members: returns 200 `{}`.

**Client:** Fine.

**16.** New endpoint `POST /logout`, any logged-in member: signs that member out on all devices and returns 200 `{}`.

**Client:** Fine.

**17.** New endpoint `POST /members/{id}/logout`, organisers only: signs that member out on all devices and returns 200 `{}`.

**Client:** Fine.

**18.** Past trips are asked for with `GET /trips?past=true`, which lists past and upcoming trips together, soonest first.

**Client:** Fine.

**19.** `POST /trips/{id}/cancel` takes an optional string field `reason`.

**Client:** Fine.

**20.** A trip's `contacts` is returned to anyone logged in as `[{"member_id", "name"}]`, with names shortened to the "Mary O." form for ordinary members.

**Client:** Fine.

**21.** `PATCH /trips/{id}` changes contacts with `"contacts": [member_id, ...]`, which replaces the whole list and accepts only current organisers.

**Client:** Fine.

**22.** Every returned trip also has `cancelled` as `true` or `false`, and `my_booking`, which is `null` or `{"status": "going" or "waiting", "position": number or null, "guest_name": string or null}`.

**Client:** The member's own state should be `me`, not `my_booking`. It is `{"status": "going" | "waiting" | "offered" | "none"}`, with `position` when waiting, so it is never null.

**23.** Every returned trip also has `can_accept`: `true` when the caller is waiting and there is a late free place they can take, otherwise `false`.

**Client:** Fine.

**24.** The `going` list shown to a member with a place is `[{"name": "Mary O."}, {"name": "Mary O. + guest"}]`, one entry per booking.

**Client:** Fine.

**25.** Each entry in the organiser's `going` and `waiting` lists also has `guest_name`, a string or `null`.

**Client:** Fine.

**26.** `POST /trips/{id}/accept` takes `{}` (organisers may add `member_id`) and returns 200 `{"status": "going"}`.

**Client:** Fine.

**27.** `POST /trips/{id}/dropout`, `PATCH /trips/{id}`, `POST /trips/{id}/cancel` and `DELETE /members/{id}` return 200 with the body `{}`.

**Client:** Fine.

**28.** `GET /log`, organisers only, returns `{"entries": [{"at", "actor_id", "action", "member_id", "trip_id", "details"}]}`, oldest first. `actor_id` is `null` for automatic moves.

**Client:** No. `GET /log` should return `{"log": [{"at", "by", "action", "member", "trip_id"}]}`, with `by` and `member` as email addresses, not ids. That's what the screens expect.

**29.** A log entry's `action` is one of `member_added`, `member_changed`, `member_removed`, `member_erased`, `signed_out`, `trip_created`, `trip_changed`, `trip_cancelled`, `signed_up`, `joined_waiting`, `guest_changed`, `dropped_out`, `accepted` or `promoted`.

**Client:** Fine.

**30.** `GET /mail/failures`, organisers only, returns `{"failures": [{"to", "subject", "kind", "created_at", "last_tried_at", "attempts", "error", "retrying"}]}`.

**Client:** Fine.

**31.** `GET /export`, organisers only, returns `{"version": 1, "exported_at", "members": [], "trips": [], "log": [], "mail": [], "config": {}, "templates": {}}`, with bookings held inside each trip.

**Client:** Fine.

**32.** A refused request returns `{"error": "<short_code>", "message": "<plain English sentence>"}`, for example `{"error": "trip_started", "message": "This trip has already started."}`.

**Client:** Fine.

**33.** Refusals use status 400 for bad input, 401 for no valid login, 403 for not allowed, 404 for not found and 409 when the current state rules it out.

**Client:** Fine.
