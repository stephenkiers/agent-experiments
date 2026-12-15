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

**1.** When an organiser signs someone up for a full trip, they join the waiting list like anyone else. Organisers can't squeeze people in over the limit, and have to raise the number of places first.

**Client:** Fine.

**2.** Members can drop out themselves at any time until the trip starts, however late, with no need to contact an organiser.

**Client:** Fine.

**3.** In the last 24 hours, while anyone is waiting, a free place is kept for the waiting list. A member who isn't on it joins the list, is told there is a place free, and can accept it like the others.

**Client:** Fine.

**4.** If a trip's date or time changes, everyone keeps their place or spot in the queue without having to confirm. Everyone going or waiting is emailed the old and new times.

**Client:** Fine.

**5.** When a trip moves to a new time, people with a place get a fresh reminder for the new date, even if one has already gone. This is the one exception to a single reminder.

**Client:** Fine.

**6.** Changing a trip's title, meeting point or description sends no email. Changing the number of places emails only those who get a place or are offered one.

**Client:** Fine.

**7.** When an organiser adds places, people waiting move up automatically in order. In the last 24 hours they are all emailed to accept instead.

**Client:** Fine.

**8.** Members get an email confirming their own sign-up, joining the waiting list, adding or removing a guest, and dropping out.

**Client:** Fine.

**9.** The trip's contacts are emailed when, in the last 2 days before a trip, someone drops out, gets a place from the waiting list, or a free place is offered round. This lets them phone anyone who may not see email.

**Client:** Fine.

**10.** A member can remove their guest and keep their own place or spot in the queue, by dropping out with a note that it is only the guest. The freed place is passed on by the usual rules.

**Client:** Fine.

**11.** A member who is already waiting can add a guest without losing their spot, and then both wait for two places.

**Client:** Fine.

**12.** In the going list other members see, a guest shows only as part of the member, like "Mary O. + guest". Organisers see the guest's name.

**Client:** Fine.

**13.** An organiser can hide a particular member from the going list that other members see, for example after a harassment concern. Organisers still see them, and the numbers still count them.

**Client:** Fine.

**14.** Organisers take up places like anyone else when they go on a trip.

**Client:** Fine.

**15.** There is no limit on how many trips or waiting lists a member can be on, even for trips on the same day.

**Client:** Fine.

**16.** Sign-up for a trip opens as soon as an organiser creates it. There are no opening or closing dates.

**Client:** Fine.

**17.** No email goes out to the club when a new trip is added.

**Client:** Fine.

**18.** Members can't choose which emails they get.

**Client:** Fine.

**19.** A new member is sent a welcome email telling them they can ask for a login link.

**Client:** Fine.

**20.** Emails never include other members' names or phone numbers. The exceptions are the news sent to a trip's contacts, which names the member concerned, and the organiser contact addresses used for replies.

**Client:** Fine.

**21.** Any organiser can add or remove members and other organisers, including the first organiser. Nothing is reserved for one person.

**Client:** Fine.

**22.** Removing or demoting the last organiser is refused with a plain message.

**Client:** Fine.

**23.** Organisers can change a member's name, phone number, email address and organiser status. Members can change only their own name and phone number.

**Client:** Fine.

**24.** Adding a removed member's email address again switches their old record back on, with its history. Places they lost are not given back.

**Client:** Fine.

**25.** A removed member's guest is taken off trips with them. A removed or demoted organiser is also taken off every trip's contacts.

**Client:** Fine.

**26.** Names, contact details, trip history and the record of actions are kept indefinitely. Nothing is deleted automatically.

**Client:** Fine.

**27.** If a member asks to be erased, an organiser can remove them and wipe their name, email and phone. Past trips then show "Former member".

**Client:** Fine.

**28.** Once a trip has started, organisers can no longer edit or cancel it.

**Client:** Fine.

**29.** A cancelled trip can't be reopened or edited, and nobody can sign up or drop out. Organisers create a new trip instead.

**Client:** Fine.

**30.** An organiser can give a reason when cancelling, which is included in the email. It isn't compulsory.

**Client:** Fine.

**31.** Besides title, start time and places, a trip can have an optional meeting point and description. Cost, difficulty and end date can be written in the description.

**Client:** Fine.

**32.** No safety details, emergency contacts, medical notes or ages are collected, and there are no special rules for under-18s.

**Client:** Fine.

**33.** Any current member can join any trip. There are no restrictions by experience, age or subscription.

**Client:** Fine.

**34.** The service takes no payments or deposits, and does not record who turned up or penalise late drop-outs or no-shows.

**Client:** Fine.

**35.** An offer of a late free place stays open until someone takes it or the trip starts, with no second email. Anyone trying after it has gone is told so and stays on the waiting list.

**Client:** Not quite. As soon as someone takes the place, everyone else who was offered it is emailed that it's gone, so nobody turns up thinking they're going. If the place is still empty a set number of hours before the start, the trip's contacts are emailed. That's `empty_place_alert_hours` in the config, 6 unless changed.

**36.** In the last 24 hours, a member waiting with a guest can accept only if two places are free.

**Client:** Fine.

**37.** People still waiting when a trip starts simply don't go, and get no further email.

**Client:** Fine.

**38.** Signing up again when already signed up changes nothing and shows your current status, unless it adds a guest.

**Client:** Fine.

**39.** Dropping out of a trip you aren't on is refused with a plain message.

**Client:** No. Dropping out when you're not on the trip should succeed and return their current state, not an error. They click twice, and an error makes them phone.

**40.** A new trip must have a title, a start time in the future and at least one place. Otherwise it is refused with the reason.

**Client:** Fine.

**41.** A new member must have a name and a valid-looking email address. The phone number is optional.

**Client:** Fine.

**42.** The record that organisers can read also includes members' own sign-ups, drop-outs, guest changes and acceptances, so disputes can be checked. It can't be edited.

**Client:** Fine.

**43.** Asking for a new login link leaves earlier links working until their seven days are up.

**Client:** Fine.

**44.** Members can sign out on the device they're using, or sign out everywhere if a phone is lost.

**Client:** Fine.

**45.** Removing a member also stops any login links already emailed to them.

**Client:** Fine.

**46.** A failed email is retried at growing intervals for up to 24 hours, then left on the failures list. Nobody is emailed about the failure, so organisers need to check the list.

**Client:** Fine.

**47.** A reminder or offer that is out of date, because the trip has started or been cancelled or the person has dropped out, is not sent or retried.

**Client:** Fine.

**48.** Existing members are added one at a time by an organiser. There is no bulk import.

**Client:** Fine.

**49.** Text messages are not included.

**Client:** Fine.

**50.** On first start, a settings file is created with the agreed numbers. Changes to it take effect after a restart.

**Client:** Fine.

**51.** If the settings file has a mistake in it, the service refuses to start and says what is wrong.

**Client:** Fine.

**52.** If the secretary's rewording breaks an email template, the standard wording is sent instead and the problem is written to the server's error log.

**Client:** Fine.

**53.** If no club contact address has been set and a trip has no contacts, its emails go out with no reply address.

**Client:** Fine.

**54.** The service does not alert anyone if it stops or hits errors. Whoever runs it has to check that it is up and read its error log.

**Client:** Fine.

**55.** The service makes no backups of its own. After restoring an older copy, recent sign-ups would be lost and some emails could be sent again.

**Client:** Fine.

# The names a developer sent the client, and what the client said

**1.** Setting `MAIL_SENDER` is an environment variable. Its only value for now is `outbox` (the default), which writes to `DATA_DIR/outbox/`. A real mail service will be added later as a new value, and an unknown value stops the server from starting.

**Client:** Not quite. `MAIL_SENDER` should name any importable Python module that has `send(message)`, where `message` is the dict that would have gone to the outbox. Leaving it unset writes to the outbox. That way the club can plug in a mail service later without anyone changing the server.

**2.** Setting `login_link_days` in `DATA_DIR/config.json` is a positive whole number, default 7.

**Client:** Fine.

**3.** Setting `session_days` in `DATA_DIR/config.json` is a positive whole number, default 90.

**Client:** Fine.

**4.** Setting `login_links_per_hour` in `DATA_DIR/config.json` is a positive whole number, default 3.

**Client:** Fine.

**5.** Setting `guests_per_member` in `DATA_DIR/config.json` is 0 or 1, default 1.

**Client:** Call it `guest_limit` in `config.json`, default 1. That's the name the screens expect.

**6.** Setting `contact_notice_days` in `DATA_DIR/config.json` is a whole number, default 2. It sets how long before a trip its contacts start getting drop-out, promotion and offer news.

**Client:** Fine.

**7.** Setting `mail_retry_hours` in `DATA_DIR/config.json` is a whole number, default 24.

**Client:** Fine.

**8.** In `DATA_DIR/config.json`, `reminder_hour` is a whole number from 0 to 23 (default 9), and `club_contact` is an email address or `null` (the default).

**Client:** Fine.

**9.** The server's error log is the file `DATA_DIR/error.log`.

**Client:** Fine.

**10.** Each outbox `kind` has a file `templates/<kind>.txt`. The kinds are `login`, `reminder`, `welcome`, `going`, `waiting`, `guest_added`, `guest_removed`, `dropped_out`, `promoted`, `place_offered`, `place_taken`, `time_changed`, `cancelled`, `contact_news` and `empty_place`.

**Client:** Fine.

**11.** A template's first line is `Subject: ...`, followed by a blank line and the body. The placeholders are `$name`, `$trip_title`, `$starts_at`, `$old_starts_at`, `$meeting_point`, `$link`, `$position`, `$reason`, `$member_name` and `$news`.

**Client:** Fine.

**12.** New endpoint `POST /logout`, for anyone logged in, ends the current session.

**Client:** Fine.

**13.** New endpoint `POST /logout/all`, for anyone logged in, ends all of that person's sessions.

**Client:** Fine.

**14.** New endpoint `GET /me`, for anyone logged in, returns `{"member_id", "name", "email", "phone", "organiser"}`.

**Client:** Fine.

**15.** New endpoint `GET /members`, for organisers, returns `{"members": [{"id", "name", "email", "phone", "organiser", "active", "hidden"}]}`, including switched-off members.

**Client:** Fine.

**16.** New endpoint `PATCH /members/{id}` takes any of `name`, `phone`, `email`, `organiser` and `hidden` (true leaves them off the list other members see). Organisers may change all of these for anyone, and members only their own `name` and `phone`.

**Client:** Fine.

**17.** New endpoint `POST /members/{id}/erase`, for organisers, removes the member and wipes their name, email and phone.

**Client:** Fine.

**18.** To remove only a guest, `POST /trips/{id}/dropout` takes `{"guest_only": true}`.

**Client:** Fine.

**19.** `POST /trips/{id}/cancel` takes an optional `{"reason": "..."}`.

**Client:** Fine.

**20.** A trip's optional extra fields are `meeting_point` and `description`. Both are strings, default `""`, accepted on create and edit and returned with every trip.

**Client:** Fine.

**21.** `contacts` in `PATCH /trips/{id}` is the full replacement list of organiser member ids, for example `[1, 4]`.

**Client:** Fine.

**22.** `GET /trips?past=true` returns past trips as well as upcoming ones, all sorted by `starts_at`, earliest first.

**Client:** Fine.

**23.** Every returned trip includes `contacts` as `[{"member_id", "name"}]`, `cancelled` as true or false, and `cancel_reason` as a string or `null`.

**Client:** Return `contacts` on a trip as a plain list of organiser member ids, the same as `PATCH /trips/{id}` takes, for example `[1, 4]`, not as objects. `cancelled` and `cancel_reason` are fine.

**24.** Every returned trip includes the caller's own `my_status` (`"going"`, `"waiting"` or `"not_going"`), `my_position` (number or `null`) and `my_guest_name` (string or `null`).

**Client:** Put the member's own state in one `me` object instead: `{"status": "going" | "waiting" | "offered" | "none"}`, with `position` when they're waiting. Being offered a late place needs its own state.

**25.** For a member with a place, `GET /trips/{id}` gives `going` as a list of strings such as `"Mary O."` or `"Mary O. + guest"`. Other members get no `going` field and see the count in `places_taken`.

**Client:** Make each entry in `going` an object, like `{"name": "Mary O."}` or `{"name": "Mary O. + guest"}`, not a bare string. The rest is fine.

**26.** For organisers, each entry in `going` and `waiting` also has `guest_name` (string or `null`).

**Client:** Fine.

**27.** When a late free place can be accepted, the signup reply is `{"status": "waiting", "position": 2, "place_free": true}`.

**Client:** Fine.

**28.** `POST /trips/{id}/dropout` returns `{"status": "not_going"}`, or the current `going` or `waiting` status after removing only a guest.

**Client:** Fine.

**29.** A successful `POST /trips/{id}/accept` returns `{"status": "going"}`.

**Client:** Fine.

**30.** `GET /log` returns `{"entries": [{"at", "actor_id", "action", "member_id", "trip_id", "details"}]}`, oldest first, with `null` where an id does not apply and `details` as an object.

**Client:** `GET /log` should return `{"log": [{"at", "by", "action", "member", "trip_id"}]}`. `by` and `member` should be email addresses, not ids, so an organiser can read it without looking people up.

**31.** The log's `action` values are `member_added`, `member_changed`, `member_removed`, `member_erased`, `trip_created`, `trip_changed`, `trip_cancelled`, `signed_up`, `dropped_out`, `guest_added`, `guest_removed`, `accepted` and `promoted`.

**Client:** Fine.

**32.** `GET /mail/failures`, for organisers, returns `{"failures": [{"to", "subject", "kind", "attempts", "first_failed_at", "last_error", "retrying"}]}`.

**Client:** Fine.

**33.** Successful calls whose reply body is left open, including `POST /login/request` and `GET /health`, return `{}`.

**Client:** Fine.

**34.** In each outbox file, `reply_to` is always a list of email addresses, and is `[]` when there is no reply address.

**Client:** Fine.

**35.** A refused request returns `{"error": "<code>", "message": "<plain English>"}`.

**Client:** Fine.

**36.** The refusal `error` codes are `bad_request`, `not_logged_in`, `not_allowed`, `not_found`, `duplicate_email`, `last_organiser`, `trip_started`, `trip_cancelled`, `no_room_for_guest`, `guest_limit`, `not_waiting` and `place_gone`.

**Client:** Fine.
