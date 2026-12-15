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

**1.** If a member signs up for a trip they already have a place on or are already waiting for, I will just tell them their current status and change nothing. This is so a double tap doesn't cause trouble. I'm assuming screens and phones will sometimes send the same request twice.

**Client:** Fine.

**2.** If a member drops out of a trip they are not on, I will refuse with a plain message saying they aren't on it. This is so nobody thinks they have cancelled something that never existed. I'm assuming a clear refusal is more useful to the screen builders than a silent success.

**Client:** No, don't refuse it. Dropping out when they're not on the trip should succeed and just return their current state, because they click twice and an error makes them phone.

**3.** If a member on the waiting list drops out, I will take them off the list and move everyone behind them up one. This is so the order stays first come, first served with no gaps. I'm assuming people leave the waiting list as often as they leave a trip.

**Client:** Fine.

**4.** If a member wants to remove only their guest, they send a drop-out with `guest_only: true`. I will keep the member's place and free the guest's place by the normal rules. This is so a guest pulling out doesn't cost the member their seat. I'm assuming this is a common case and that the member would not want to lose their own place.

**Client:** Fine.

**5.** If a member who is going wants to add a guest and there is room, I will add the guest and take another place. This is so a late decision to bring a partner is easy. I'm assuming the guest is added with the same sign-up call and only one guest is allowed.

**Client:** Fine.

**6.** If an organiser signs someone up on a full trip, I will put that member on the waiting list like anyone else and never go over the limit. This is so the places number stays true. I'm assuming organisers who want more room will raise the places instead.

**Client:** Fine.

**7.** If an organiser signs up or drops out a member, I will email that member saying an organiser did it, and I will write it in the log with the organiser's name. This is so nobody is surprised and disputes can be checked. I'm assuming members who phone still read their email later.

**Client:** Fine.

**8.** If a member signs up, joins the waiting list or drops out themselves, I will email them a short confirmation, and I will also write it in the log. This is so they have proof of what happened and the club can answer "I never dropped out". I'm assuming members want a confirmation and the club wants a complete record, not only organiser actions.

**Client:** Fine.

**9.** If someone moves up from the waiting list, I will email them that they now have a place, and the mail will say how to drop out. This is so a place isn't wasted by someone who doesn't know they have it. I'm assuming they will read mail before the trip.

**Client:** Fine.

**10.** If places on a trip are increased, I will give the new places to the people waiting, in order, by the same rules as a freed place, and email them. This is so seats don't sit empty. I'm assuming organisers raise places mainly to let waiting people in.

**Client:** Fine.

**11.** If an organiser changes the start time of a trip, everyone keeps their place and I will email everyone going or waiting the new time. This is so nobody has to sign up again. I'm assuming people whose plans can't fit will drop out themselves.

**Client:** Fine.

**12.** If a trip's start time moves, I will work out the reminder from the new time. If the reminder had already gone, a new one goes at the new reminder time, and each reminder is still sent only once for its time. This is so people are reminded of the right day. I'm assuming a second reminder after a change is welcome.

**Client:** Fine.

**13.** If an organiser changes only the title, I will email everyone going or waiting the new title. I will not email for a places change on its own, except for the promotion mails it causes. This is so people hear about changes that affect them without extra mail. I'm assuming a places change is of no interest to those already going.

**Client:** Fine.

**14.** If an organiser cancels a trip, they may add a reason, and I will put it in the cancellation email if they do. This is so people know why without phoning. I'm assuming a reason is optional and the screen builders will offer a box for it.

**Client:** Fine.

**15.** If anyone tries to sign up, drop out or edit a trip that has been cancelled, I will refuse with a plain message that the trip is cancelled. This is so nothing changes on a trip that isn't happening. I'm assuming a cancelled trip never needs reopening; the organiser makes a new trip.

**Client:** Fine.

**16.** If an organiser tries to edit a trip after it has started, I will refuse with a plain message that it has started. This is so the record of who went isn't rewritten. I'm assuming no one needs to fix a trip after it began.

**Client:** Fine.

**17.** If an organiser sets places to zero, a negative number or something that isn't a whole number, or sets a title that is empty, I will refuse with a message saying which field is wrong. This is so a typo doesn't make a broken trip. I'm assuming every trip has at least one place.

**Client:** Fine.

**18.** If an organiser creates a trip starting in the past, I will refuse it. This is so nobody makes a trip that is already closed to sign-ups. I'm assuming old trips never need to be added later.

**Client:** Fine.

**19.** If a trip has places and sign-up is open, I will open sign-up as soon as the trip is created and close it only when the trip starts. This is because you said right up to the start. I'm assuming no trip needs a separate opening date for now.

**Client:** Fine.

**20.** If a trip is listed, I will show only its title, start time, places, places taken, whether it is cancelled and its contacts, with no meeting point, cost or description. This is to keep the first version small. I'm assuming the club will tell members these details some other way for now.

**Client:** Fine.

**21.** If someone asks for the trip list with `include_past=true`, I will include trips that have already started, otherwise I will leave them out. This is because you said past ones are left out unless asked for. I'm assuming the screen builders will pass that on a "show past trips" option.

**Client:** Fine.

**22.** If a member has a place, the going list they see will show a guest as "Mary O. + guest", without the guest's name. Organisers see the guest's full name. This is so members can see how many are coming without names of people they don't know being shown. I'm assuming guest names are for organisers only.

**Client:** Fine.

**23.** If a member is a guest's host and the guest is on the trip, they count as two places in places taken. This is so the numbers match the seats. I'm assuming a guest always takes a full place.

**Client:** Fine.

**24.** If an organiser goes on a trip, they count towards the places like anyone else. This is so the limit means the number of seats. I'm assuming organisers sit in the same coach or cars as everyone.

**Client:** Fine.

**25.** If someone is on many trips on the same day or has lots of waiting lists, I will not stop them. This is so the service doesn't make rules the club hasn't asked for. I'm assuming people can judge their own diaries.

**Client:** Fine.

**26.** In the last 24 hours, if a place is free and people are waiting, I will let whoever asks first take it, whether they are waiting or not, through sign-up or `accept`. This is so the seat doesn't stay empty while we sort out who is entitled. I'm assuming people waiting are emailed at the same moment and so have a fair chance.

**Client:** Fine.

**27.** If someone tries to accept a late place that is already gone, or isn't waiting, or has a guest and only one place is free, I will refuse with a plain message and leave them where they were. This is so nobody believes they have a place when they don't. I'm assuming people will accept quickly and often lose the race.

**Client:** Fine.

**28.** If a place is freed in the last 24 hours, I will also email the trip's contacts saying so, and when someone takes it. This is so organisers can phone members who don't read email. I'm assuming a few extra emails to organisers are better than an empty seat.

**Client:** Fine.

**29.** If a trip's contact organiser is removed from the club or stops being an organiser, I will take them off that trip's contacts. This is so replies don't go to someone who can't act. I'm assuming contacts must always be current organisers.

**Client:** Fine.

**30.** If an organiser removes another organiser, including the first one, I will allow it, but I will refuse if it would leave the club with no organiser. This is because any organiser can do anything, but the club must never be locked out. I'm assuming at least two people share the work.

**Client:** Fine.

**31.** If an organiser makes a member an organiser or takes it away, I will allow it for any member and write it in the log. This is so the committee can change over without a programmer. I'm assuming organisers are trusted.

**Client:** Fine.

**32.** If an organiser tries to add a member whose address matches a removed member, I will switch the old record back on with the same id, update their name and phone, and keep their history. This is so trip history stays under one person. I'm assuming a returning member is the same person.

**Client:** Fine.

**33.** If a member is removed, I will end their login sessions at once, remove their guest too, and refuse any login links for their address with the usual identical reply. This is so a removed person has no access. I'm assuming removal is meant to be immediate.

**Client:** Fine.

**34.** If a member asks for a login link while they already have an older one, both links will work until they expire. This is because mail arrives late and people click old emails. I'm assuming a lot of members have more than one link in their inbox.

**Client:** Fine.

**35.** If a login link is wrong, expired or belongs to a removed member, I will refuse with the same plain message in each case. This is so nobody can learn who is in the club. I'm assuming the screens just say to ask for a new link.

**Client:** Fine.

**36.** If someone wants to log out, I will provide `POST /logout` to end just that session. This is so a shared or lost phone can be cut off. I'm assuming an organiser removing the member covers a lost phone for everyone else.

**Client:** Fine.

**37.** If organisers want to change a member's name, phone or email, they use `PATCH /members/{id}`, and the same email rules apply. Members can't change their own details. This is so the list the club relies on stays correct. I'm assuming organisers are told by phone or email when something changes.

**Client:** Fine.

**38.** If a member is added with no phone number, I will accept it and show an empty phone. Name and email are required. This is so a member without a phone isn't blocked. I'm assuming a few members won't give one.

**Client:** Fine.

**39.** If the club has no list of members to load, I will not build a bulk upload. Organisers add members one at a time with `POST /members`. This is to keep the first version small. I'm assuming whoever loads the 200 members can write a short script.

**Client:** Fine.

**40.** If a mail can't be sent, I will retry every 15 minutes for 3 days and then leave it on `GET /mail/failures`. This is so a short outage fixes itself but a bad address gets noticed. I'm assuming with the file outbox this will rarely happen.

**Client:** Fine.

**41.** If something unexpected goes wrong in the server, I will answer 500 with a plain message, no technical detail, and write the detail to `server.log` in `DATA_DIR`. This is so whoever runs it can find the cause. I'm assuming someone will look at that file when members report problems.

**Client:** Fine.

**42.** If a request has no login, I will answer 401; if a member tries an organiser action, 403; if something doesn't exist, 404; if it clashes with the state of the trip, 409; if the request is malformed, 400. Each has a plain message. This is so the screen builders can show something useful. I'm assuming they will show our message to the user.

**Client:** Fine.

**43.** If two people sign up for the last place at the same moment, I will handle one request at a time so only one gets it and the other is put on the waiting list. This is so a trip is never overbooked by accident. I'm assuming 200 members never need more speed than this.

**Client:** Fine.

**44.** If the server is restarted, I will keep every sign-up, waiting list, login, reminder-sent record and unsent mail in `DATA_DIR`, and carry on. This is so a restart loses nothing and nobody gets a reminder twice. I'm assuming the folder is on a disk that survives restarts.

**Client:** Fine.

**45.** If data has to be restored from a copy, I will keep everything in plain files inside `DATA_DIR`, so copying the folder is the backup. Recent sign-ups since the copy would be lost and some mails could go out again. I'm assuming the club accepts that and will check with the log.

**Client:** Fine.

**46.** If `config.json` doesn't exist on first start, I will create it with the defaults: 24 late hours, reminder 2 days at 09:00, one guest, `Europe/London`, and the organiser's email as `club_contact`. If a value is invalid, I will refuse to start and say which one. This is so mistakes in the committee's numbers are caught early. I'm assuming whoever edits it restarts the server afterwards.

**Client:** Fine.

**47.** If the secretary edits a template, I will use the new wording on the next mail without a restart, with fields like {name} and {title} filled in. If a template is broken, I will use the built-in wording and write a note in `server.log` so no mail is lost. This is so wording mistakes don't stop emails. I'm assuming the secretary will keep the field names as they are.

**Client:** Fine.

**48.** If the club moves to a real mail service, `MAIL_SENDER` chooses it, and the default writes files to the outbox. This is so nothing else changes. I'm assuming a new sender will be added as a small separate piece of code when the service is known.

**Client:** Fine.

**49.** If an email goes to a member about a trip, I will include only that member's own details and the trip's, never another member's name or phone. This is so contact details don't get around. I'm assuming members who want to talk to each other will do it themselves.

**Client:** Fine.

**50.** If a member's login email is requested for an address with different case or spaces, I will treat it as the same address, including for the limit of 3 an hour. This is so tidy-up differences don't bypass the rules. I'm assuming no two members really need to be told apart by case.

**Client:** Fine.

**51.** If the club asks about under-18s, special needs, emergency contacts, payments, restricted trips or no-show tracking, I will build none of it now. This is because you haven't thought about it and I won't guess at personal data. I'm assuming all members are adults and every trip is open to all.

**Client:** Fine.

**52.** If `ORGANISER_EMAIL` is not set when the server first starts, I will refuse to start and say so. This is so the club is never left with nobody who can log in. I'm assuming whoever starts the server sets it.

**Client:** Fine.

# The names a developer sent the client, and what the client said

**1.** Setting `late_window_hours`, `reminder_days`, `reminder_hour`, `timezone` and `club_contact` live in `DATA_DIR/config.json` as one flat JSON object. I will add these keys to the same file. `reminder_days` and `reminder_hour` are whole numbers, and `reminder_hour` is 0 to 23.

**Client:** Fine.

**2.** Setting `max_guests` in `DATA_DIR/config.json`: a whole number of guests per member per trip, 0 or more, default 1.

**Client:** Call it `guest_limit`, not `max_guests`. It still defaults to 1 and lives in `config.json`.

**3.** Setting `login_link_days` in `DATA_DIR/config.json`: a positive whole number of days a login link stays valid, default 7.

**Client:** Fine.

**4.** Setting `session_days` in `DATA_DIR/config.json`: a positive whole number of days a session lasts, default 90.

**Client:** Fine.

**5.** Setting `login_requests_per_window` in `DATA_DIR/config.json`: a positive whole number of login links allowed per address in the window, default 3.

**Client:** Fine.

**6.** Setting `login_window_minutes` in `DATA_DIR/config.json`: a positive whole number of minutes for the login-link limit window, default 60.

**Client:** Fine.

**7.** Setting `mail_retry_minutes` in `DATA_DIR/config.json`: a positive whole number of minutes between retries of a failed mail, default 15.

**Client:** Fine.

**8.** Setting `mail_retry_days` in `DATA_DIR/config.json`: a positive whole number of days to keep retrying before the mail stays only on `GET /mail/failures`, default 3.

**Client:** Fine.

**9.** Setting `MAIL_SENDER` is an environment variable. Its value is the name of a sender. The only value now is `file`, the default, which writes JSON files to `DATA_DIR/outbox/`. An unknown value stops the server at start with a message naming it.

**Client:** No, `MAIL_SENDER` should name an importable Python module that has `send(message)`, where `message` is the dict that would have gone to the outbox. If it isn't set, mail is written to the outbox. That way a new mail service can be plugged in without touching the rest.

**10.** If `config.json` holds an invalid value or an unknown key, the server exits with a non-zero status and prints the key name and the reason to stderr.

**Client:** Fine.

**11.** Each template is a plain text file `DATA_DIR/templates/<kind>.txt`, where `<kind>` is the mail's kind. The first line is `Subject: <text>`, then a blank line, then the body. A missing file is created from the built-in wording on first start.

**Client:** The templates go in a `templates/` folder beside `server.py`, not in `DATA_DIR`, one text file per kind of mail.

**12.** Mail kinds I will use besides `login` and `reminder`: `signup`, `waiting`, `dropout`, `promoted`, `late_place_free`, `late_place_taken`, `cancelled`, `trip_changed`, `organiser_action`.

**Client:** Fine.

**13.** Template fields available in every template: `{name}`, `{title}`, `{starts_at}` and `{contacts}`. `{starts_at}` is written in club time like `Sat 02 May 2027 at 08:00`.

**Client:** Fine.

**14.** Extra template fields: `{reason}` in `cancelled`, `{old_starts_at}` and `{old_title}` in `trip_changed`, `{position}` in `waiting`, `{organiser}` in `organiser_action`, and `{link}` in `login`.

**Client:** Fine.

**15.** Every outbox mail file has `to`, `subject`, `body`, `kind`, plus `reply_to` (a list of addresses, empty for login mail) and `created_at` (ISO 8601 UTC).

**Client:** Fine.

**16.** Mail about a trip is sent with `reply_to` set to the trip's contacts' addresses, or to `[club_contact]` if there are none.

**Client:** Fine.

**17.** Mails in the kinds `late_place_free` and `late_place_taken` go to the trip's contacts, and `late_place_free` also goes to everyone waiting. The contacts' mail contains no member names or phone numbers.

**Client:** Fine.

**18.** A refused call answers with a 4xx status and the body `{"error": "<plain message>"}`, and no other fields. A 500 answers `{"error": "Something went wrong on our side."}`.

**Client:** Call the field `message`, not `error`. Every refusal carries a `message` that's a full plain sentence a member could read, because the screens will show it as it is.

**19.** `POST /login/request` always answers 200 `{"ok": true}`, whether the address is a member, unknown, removed or over the limit.

**Client:** Fine.

**20.** A bad, expired or removed-member token on `POST /login` answers 401 `{"error": "This link doesn't work. Ask for a new one."}`. A missing or invalid session on any other call answers 401 with a different plain message.

**Client:** Put the wording in `message`, not `error`. Every refusal body uses `message`.

**21.** `POST /logout` takes `{}` and answers 200 `{}`. It ends only the session used for the call.

**Client:** Fine.

**22.** `GET /members` (organiser only) answers 200 `{"members": [...]}`, each `{"id", "email", "name", "phone", "organiser", "active"}`, including removed members with `active: false`. I add it so organisers can find ids.

**Client:** Fine.

**23.** `POST /members` requires `email` and `name`, and `phone` may be empty or left out. A duplicate address of an active member is refused with 409. An address of a removed member re-activates that record and answers 201 with the same `id`.

**Client:** Fine.

**24.** `PATCH /members/{id}` (organiser only) accepts any of `name`, `phone`, `email`, `organiser` and answers 200 with the member in the same shape as in `GET /members`.

**Client:** Fine.

**25.** `DELETE /members/{id}` answers 200 `{}`. It is refused with 409 if it would remove the last active organiser, and a repeat on an already removed member also answers 200.

**Client:** Fine.

**26.** `POST /trips` may also carry `contacts`, a list of member ids who must be active organisers. If left out it is `[<creating organiser's id>]`. A start in the past, empty title or invalid `places` is refused with 400 and the error names the field.

**Client:** Fine.

**27.** `PATCH /trips/{id}` also accepts `contacts` (list of organiser member ids) and answers 200 with the full trip in the shape the caller would get from `GET /trips/{id}`.

**Client:** Fine.

**28.** `POST /trips/{id}/cancel` accepts an optional body `{"reason": "<text>"}` and answers 200 with the trip, which has `cancelled: true`.

**Client:** Fine.

**29.** In every trip response `contacts` is a list of `{"member_id", "name"}`, and `cancelled` is always present as true or false. A trip returned to a member also has `status` (`going`, `waiting` or `none`), `position` when waiting, and `guest_name` (string or null).

**Client:** A member's own state goes in `me`, as `{"status": ...}` with `position` when waiting. The status can be `going`, `waiting`, `offered` or `none`. Don't put it at the top level of the trip.

**30.** For a member with a place, `GET /trips/{id}` has `going` as a list of strings like `"Mary O."`, or `"Mary O. + guest"` when that member has a guest, and members without a place get no `going` key. Organisers get the contract's `going` and `waiting` objects, each with an added `guest_name` (string or null).

**Client:** For a member with a place, `going` should be a list of objects like `{"name": "Mary O."}`, not plain strings.

**31.** `GET /trips?include_past=true` returns past trips as well, soonest first. A `GET /trips` list has the same fields per trip as `GET /trips/{id}` for the same caller, except the `going` and `waiting` lists.

**Client:** Fine.

**32.** `POST /trips/{id}/signup` accepts `{"member_id": <id>, "guest_name": "<text>"}`, both optional, and `member_id` is for organisers only (a member passing another id gets 403). It answers 200 with `{"status": "going"}` or `{"status": "waiting", "position": n}`, plus `"guest_name"` when there is a guest.

**Client:** Fine.

**33.** `POST /trips/{id}/dropout` accepts `{"member_id": <id>, "guest_only": true}`, both optional. It answers 200 `{"status": "none"}` or the current `{"status": "going"}` or `{"status": "waiting", "position": n}`, so a repeated call answers 200 with the current state.

**Client:** Fine.

**34.** `POST /trips/{id}/accept` takes `{}` or `{"guest_name": "<text>"}` and answers 200 `{"status": "going"}`. A failed accept answers 409 with `{"error": ...}`.

**Client:** A failed accept should carry its plain sentence in `message`, not `error`.

**35.** `GET /log` (organiser only) answers 200 `{"entries": [...]}` oldest first, each `{"at", "actor_id", "actor_name", "action", "trip_id", "member_id", "detail"}`, with `trip_id` or `member_id` null when not relevant. Optional query filters are `trip_id` and `member_id`.

**Client:** Make it `{"log": [...]}`, with each entry `{"at", "by", "action", "member", "trip_id"}`. `by` and `member` should be email addresses.

**36.** Log `action` words: `signup`, `waiting`, `dropout`, `promoted`, `accepted`, `trip_created`, `trip_changed`, `trip_cancelled`, `member_added`, `member_changed`, `member_removed`, `organiser_changed`.

**Client:** Fine.

**37.** `GET /mail/failures` (organiser only) answers 200 `{"failures": [...]}`, each `{"to", "subject", "kind", "first_failed_at", "attempts", "last_error"}`.

**Client:** Fine.
