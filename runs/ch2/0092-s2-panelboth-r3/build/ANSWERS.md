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

**Q56.** Over the next two years, is there any other system this should connect to or take information from, such as a club website, a membership or subscriptions database, or members' phone calendars, and if so which should hold the master list of members?

**A.** The national association plans one login for all clubs, so how a member is identified has to be swappable by a setting. Something like `AUTH=header`, which trusts the `X-Member-Email` header and sends no links. Which system holds the master member list I haven't thought about. Your call.

**Q57.** Might another club, branch or separate section (say, a second walking group with its own organisers and members) need to use this same service, or will it only ever serve your one club?

**A.** I haven't thought about that. Your call.

**Q58.** Might people who aren't full members need to see or book trips, such as visitors from other clubs, prospective members on a taster walk, or the public browsing the programme without logging in?

**A.** No. Only people an organiser has added as members can log in or sign up, and nobody registers themselves. Open sign-up invites strangers on to trips.

**Q59.** Where do you expect this to run over the next two years (a volunteer's own computer, a rented server, a hosting company), and if it had to move or pass to a different volunteer, what must move with it?

**A.** Where it runs I haven't thought about. Your call. What must move with it is everything: an organiser can take it all out as one JSON file with `GET /export`, and a new server started with `IMPORT_FILE` picks up from that file.

**Q60.** If the club stopped using this or switched to another tool, what would you need to take with you, for example the member list and trip history as spreadsheets?

**A.** Everything, whole, not just bits of it as spreadsheets. An organiser takes it out as one JSON file with `GET /export`, and that includes trips, members, places, waiting order, the organiser log and failed mail. The club must be able to leave.

**Q61.** How much could the club grow in two years, in members and in trips per year: roughly what you have now, or several times bigger?

**A.** I haven't thought about that. Your call.

**Q62.** Will the way you arrange trips change, for example regular weekly walks, multi-day weekends or trips with separately limited things like minibus seats and beds?

**A.** I haven't thought about that. Your call.

**Q63.** Is there anything that would make the club give up on this within two years, or that it absolutely must be able to do by then, that we haven't covered?

**A.** Nothing comes to mind. Ask me about anything specific.

# The plan a developer sent the client, and what the client said

**1.** In the last 24 hours, if people are waiting and a place is free, a member who signs up who wasn't already waiting joins the back of the list. They are offered the free place straight away, and whoever accepts first gets it.

**Client:** Fine.

**2.** In the last 24 hours, an organiser can give a free place to any waiting member by signing them up on their behalf, so someone who phones doesn't have to accept by email.

**Client:** Fine.

**3.** In the last 24 hours, the "a place is free" email goes only to waiting people who would fit, so someone with a guest isn't offered a single place. It is sent again each time another place frees up.

**Client:** No. In the last 24 hours everyone waiting is emailed and the first to accept with `POST /trips/{id}/accept` gets it. Someone with a guest is still told, because an empty seat is the worst outcome.

**4.** In the last 24 hours, if nobody accepts a free place, it stays open to the waiting list until the trip starts.

**Client:** Yes, it stays open until the start. If it's still empty a set number of hours before, the trip's contacts are emailed. That's `empty_place_alert_hours` in the config, 6 unless changed.

**5.** When a member drops out, or a place is offered, in the last 24 hours, the trip's contacts are emailed so they can phone people. At other times organisers get no email about drop-outs or move-ups.

**Client:** Fine.

**6.** Members can drop out themselves at any time until the trip starts, with no earlier deadline on any trip.

**Client:** Fine.

**7.** An organiser signing someone up for a full trip cannot go over the limit. The member joins the waiting list like anyone else, and to squeeze them in the organiser raises the number of places.

**Client:** Fine.

**8.** If an organiser raises the places while others are already waiting, the extra places go to the waiting list by the usual rules, including the 24-hour rule.

**Client:** Fine.

**9.** Members get an email confirming their own sign-up, joining the waiting list or drop-out, as well as anything done for them.

**Client:** Fine.

**10.** When a trip's date or time changes, everyone keeps their place or their spot in the queue, and all of them are emailed the old and new times.

**Client:** Fine.

**11.** When a trip moves after its reminder has gone, those going get one new reminder for the new date, sent 2 days before it, or straight away if that moment has passed.

**Client:** Fine.

**12.** When a trip's title changes, everyone going or waiting is emailed. A change to the number of places alone sends nothing, except to anyone who gets or is offered a place because of it.

**Client:** Fine.

**13.** A cancellation has no box for a reason. The email says the trip is cancelled, and replies go to the trip's contacts.

**Client:** Fine.

**14.** A cancelled trip cannot be reopened. An organiser makes a new one, and members sign up again.

**Client:** Fine.

**15.** Once a trip has started or been cancelled, its title, time, places and contacts can no longer be changed, and organisers cannot add or drop people either.

**Client:** Fine.

**16.** A member removes just their guest by dropping out with "guest_only". They keep their own place or spot in the queue, and the freed place goes to the waiting list by the usual rules.

**Client:** Fine.

**17.** A member with a place can add a guest later if there is room. A second sign-up with a different guest name simply renames the guest.

**Client:** Fine.

**18.** A waiting member cannot add a guest if that would mean a second place on a full trip. Their spot stays as it was.

**Client:** Fine.

**19.** When a member with a guest drops out without saying "guest only", both come off the trip.

**Client:** Fine.

**20.** In the going list that members see, a guest appears as "Mary O. + guest", without the guest's name. Organisers see the guest's name.

**Client:** Fine.

**21.** There is no way to hide a particular member from the going list that other members on the trip see.

**Client:** Fine.

**22.** A member on the waiting list is shown their own position, but not who else is waiting.

**Client:** Fine.

**23.** Organisers who go on a trip take a place and queue like any other member.

**Client:** Fine.

**24.** There is no limit on how many trips or waiting lists a member can be on, even for trips at the same time.

**Client:** Fine.

**25.** Members can sign up for any trip as soon as it is created. There are no opening or closing dates and no restrictions by experience, age or paid-up status.

**Client:** Fine.

**26.** Nobody is emailed just because a new trip is added, and members cannot choose which emails they get.

**Client:** Fine.

**27.** Emails to members never include another member's name or phone number, apart from organisers' addresses for replies.

**Client:** Fine.

**28.** A trip holds only its title, start time, places and contacts. There is no meeting point, description, cost or end date, and no weekly repeats.

**Client:** Fine.

**29.** Payments, deposits, emergency contacts, medical notes and records of who actually turned up are all left out, and there are no penalties for late drop-outs.

**Client:** Fine.

**30.** The organiser log also records members' own sign-ups, drop-outs and accepted places, and every automatic move up, so "I never dropped out" can be checked. It is never trimmed.

**Client:** Fine.

**31.** Members cannot change their own name, phone or email. An organiser does it for them, and can also make a member an organiser or stop them being one.

**Client:** Fine.

**32.** Every organiser can add and remove members and other organisers, including the first one, with nothing reserved for one person.

**Client:** Fine.

**33.** Removing or demoting the last remaining organiser is refused, so the club is never left without one.

**Client:** Fine.

**34.** A member who is removed, or an organiser who is demoted, comes off the contact list of every trip.

**Client:** Fine.

**35.** Adding an address that belongs to a removed member switches their old record back on, with their history. Their old future bookings are not restored.

**Client:** Fine.

**36.** Details of removed members are kept indefinitely, and there is no button to erase or anonymise a person if they ask.

**Client:** Fine.

**37.** A new member gets no welcome email. Their first email from the service is whatever they ask for or whatever happens to them.

**Client:** Fine.

**38.** Organisers add members one at a time; there is no bulk loading of your existing list.

**Client:** Fine.

**39.** Asking for a new login link does not cancel earlier ones, which keep working for their 7 days.

**Client:** Fine.

**40.** Members can "sign out" of one device or "sign out everywhere", for a lost phone. Removing a member signs them out at once.

**Client:** Fine.

**41.** If someone drops out and later signs up again, they go to the back of any queue. They don't get a second reminder for the same date if they have already had one.

**Client:** Fine.

**42.** A repeat sign-up with nothing new just shows the member's current position. Dropping out of a trip you aren't on is refused with a plain message.

**Client:** Dropping out of a trip you aren't on shouldn't be refused. It succeeds and returns their current state, the same as a repeat sign-up. They click twice, and an error makes them phone.

**43.** A trip cannot be created or moved to a time in the past, and it must have at least one place.

**Client:** Fine.

**44.** When a reminder is overdue but the trip has already started or been cancelled, it is not sent.

**Client:** Fine.

**45.** A failed email is retried for 24 hours. After that it stays on the failures list; nobody is alerted, so organisers need to look.

**Client:** Fine.

**46.** If the club's edited wording for an email is broken or missing, the standard wording is sent instead, so the message still goes.

**Client:** Fine.

**47.** Changes to the club's settings take effect when the server is restarted.

**Client:** Fine.

**48.** If no club contact address is set and a trip has no contacts left, its emails have no reply address.

**Client:** Fine.

**49.** The export leaves out login links and sign-ins, so everyone logs in again after a move.

**Client:** Fine.

**50.** An export file is only loaded into a new, empty server, so it can never overwrite existing records.

**Client:** Fine.

**51.** With the national association's login switched on, only addresses already added as members are let in. It must only be used where the association's system is the sole way to reach the service.

**Client:** Fine.

**52.** Past trips are shown only when someone asks for them, and any logged-in member can ask.

**Client:** Fine.

**53.** The service is for one club only, sized for a few hundred members, with no separate branches or sections.

**Client:** Fine.

**54.** It can run on any computer with Python. Backups, secure web access and noticing that it has stopped are left to whoever hosts it.

**Client:** Fine.

# The names a developer sent the client, and what the client said

**1.** Setting, environment: `MAIL_SENDER` takes only `outbox` for now (the default, writing to `DATA_DIR/outbox/`), a later mail service gets its own value, and any other value stops the server at startup.

**Client:** No. `MAIL_SENDER` should name an importable Python module that has `send(message)`, where `message` is the dict that would have gone to the outbox. Writing to the outbox is just the default when it isn't set. That way the club can move to a mail service without anyone touching the rest.

**2.** Setting, environment: `AUTH` takes `link` (the default, emailed links) or `header`, and in `header` mode `POST /login/request` and `POST /login` answer 404.

**Client:** Fine.

**3.** Setting, environment: `IMPORT_FILE` is the path to an export file (default unset), and the server refuses to start if the file is invalid, or if `DATA_DIR` already holds data other than what was imported from that same file.

**Client:** Fine.

**4.** Setting, `DATA_DIR/config.json`: `reminder_hour` is a whole number from 0 to 23 in club time (default 9), and the other numeric settings are also whole numbers of 0 or more.

**Client:** Fine.

**5.** Setting, `DATA_DIR/config.json`: `club_contact` is one email address as a string, with no default (unset).

**Client:** Fine.

**6.** Mail kinds: besides `login` and `reminder`, `kind` will be `signup`, `waiting`, `promoted`, `place_free`, `dropout`, `trip_changed`, `trip_cancelled`, `organiser_alert` (late drop-out or offer) or `empty_place`.

**Client:** Fine.

**7.** Email wording: each kind has a UTF-8 file `templates/<kind>.txt` in the repository, such as `templates/place_free.txt`, whose first line is `Subject: ...`, followed by a blank line and the body.

**Client:** Fine.

**8.** Email wording: templates use `$name`, `$trip_title`, `$trip_time`, `$old_time`, `$old_title`, `$position`, `$guest_name`, `$member_name`, `$link` and `$how_to_drop_out`, each available only where it applies.

**Client:** Fine.

**9.** New endpoint: `GET /members`, organisers only, returns `{"members": [{"id", "email", "name", "phone", "organiser", "active"}]}`, including removed members with `active: false`.

**Client:** Fine.

**10.** New endpoint: `PATCH /members/{id}`, organisers only, takes any of `email`, `name`, `phone` and `organiser`, and answers 200 `{}`.

**Client:** Fine.

**11.** New endpoint: `POST /logout`, any logged-in member, ends the current session and answers 200 `{}`.

**Client:** Fine.

**12.** New endpoint: `POST /logout/all`, any logged-in member, ends all of that member's own sessions and answers 200 `{}`.

**Client:** Fine.

**13.** Query on `GET /trips`: `?past=true` returns past trips as well as upcoming ones, all ordered by start time, earliest first.

**Client:** Fine.

**14.** Trip fields: every returned trip also has `my_status`, which is `"going"`, `"waiting"` or `null` for the person asking.

**Client:** No. A member's own state goes in `me`, as `{"status": ...}`. The status is "going", "waiting", "offered" or "none", so someone who's been offered a place can see it.

**15.** Trip fields: every returned trip also has `my_position`, a number starting at 1 when the person asking is waiting and otherwise `null`.

**Client:** No. The position goes inside `me`, as `position`, and only when they're waiting. A member isn't shown how long the list is or who else is on it.

**16.** Trip fields: every returned trip also has `my_guest_name`, a string or `null`.

**Client:** Fine.

**17.** Trip fields: `contacts` is returned only to organisers, as `[{"member_id", "name", "email"}]`, and is changed by sending `PATCH /trips/{id}` an array of organiser member ids such as `{"contacts": [1, 4]}`.

**Client:** Not quite. A trip's `contacts` is a list of organiser member ids, like `[1, 4]`, both when it's set with `PATCH /trips/{id}` and when it's read back.

**18.** Trip fields: the `going` list shown to a member with a place is an array of strings, such as `["Mary O.", "John S. + guest"]`, and is absent for members without a place.

**Client:** No. The `going` list should be objects, like `[{"name": "Mary O."}, {"name": "John S. + guest"}]`. It's still left out for members without a place.

**19.** Trip fields: in the organiser's `going` and `waiting` lists, each entry also has `guest_name` (a string or `null`), with one entry per member rather than a separate one for the guest.

**Client:** Fine.

**20.** Reply from `POST /trips/{id}/signup` and `POST /trips/{id}/accept`: `{"status": "going"}` or `{"status": "waiting", "position": n}`, without extra fields.

**Client:** When someone joins the waiting list, the reply also needs `waiting: true` along with their position, so they know where they stand.

**21.** Reply from `POST /trips/{id}/dropout`: `{"status": "not_signed_up"}` after leaving or if never on the trip, and after removing only a guest it is the member's remaining `going` or `waiting` state.

**Client:** Fine.

**22.** Reply from `GET /log`: `{"log": [{"at", "actor_id", "action", "trip_id", "member_id", "details"}]}`, oldest first, where the ids may be `null` and `details` is an object.

**Client:** No. Each entry should be `{"at", "by", "action", "member", "trip_id"}`, with `by` and `member` as email addresses. Then whoever reads it can see at once who did what to whom.

**23.** Log values: `action` is one of `member_added`, `member_changed`, `member_removed`, `trip_created`, `trip_changed`, `trip_cancelled`, `signed_up`, `joined_waiting`, `dropped_out`, `guest_changed`, `accepted` or `moved_up`, and `actor_id` is `null` for automatic actions.

**Client:** The actions are fine. But who did it goes in `by`, as an email address, not in `actor_id`.

**24.** Reply from `GET /mail/failures`: `{"failures": [{"id", "to", "subject", "kind", "failed_at", "attempts", "error", "retrying"}]}`, where `failed_at` is the first failure.

**Client:** Fine.

**25.** Reply from `GET /export`: `{"version": 1, "exported_at", "members": [], "trips": [], "bookings": [], "log": [], "mail_failures": []}`, with waiting order held in `bookings`, plus any pending mail and reminder records needed to avoid sending twice.

**Client:** Fine.

**26.** Outbox files: `reply_to` is an array of addresses on trip mail, and is left out when there is no address to reply to and on login mail.

**Client:** Fine.

**27.** Refused calls: the body is `{"error": "<code>", "message": "<plain English>"}`, for example `{"error": "trip_started", "message": "This trip has already started."}`.

**Client:** Fine.

**28.** Refusal statuses: 400 for bad input, 401 for not logged in or a bad or expired token, 403 for not allowed, 404 for not found, and 409 for a clash with the current state (duplicate email, started or cancelled trip, no free place, last organiser).

**Client:** Fine.

**29.** Other successful replies: `POST /login/request`, `DELETE /members/{id}`, `PATCH /trips/{id}` and `POST /trips/{id}/cancel` answer 200 with `{}`.

**Client:** Fine.
