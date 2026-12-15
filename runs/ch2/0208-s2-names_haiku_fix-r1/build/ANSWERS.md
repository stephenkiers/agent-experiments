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

**1.** There is no cut-off for dropping out: a member can take themselves off a trip or its waiting list at any time until it starts.

**Client:** Fine.

**2.** When an organiser signs someone up for a full trip, that person joins the waiting list like anyone else; to go over the limit, the organiser first raises the number of places.

**Client:** Fine.

**3.** In the last 24 hours, if people are waiting and a place is free, a member who isn't on the waiting list can't jump in: they join the end of the list and are offered the place along with everyone else who fits.

**Client:** Fine.

**4.** If the only people waiting are members with guests and just one place is free, a member signing up without a guest gets that place.

**Client:** No. If one place is free and only member-plus-guest bookings are waiting, the place is offered to them in waiting order, one at a time, and nobody else can take it while an offer is held. Each has `claim_hours` (24 unless changed) to take it, without their guest, with `POST /trips/{id}/accept`; unclaimed, it passes to the next. Inside the last 24 hours it's first to accept instead.

**5.** Organisers count towards a trip's places like anyone else when they go.

**Client:** Fine.

**6.** A member can remove just their guest and keep their own place or spot in the queue, and any place this frees is passed on in the usual way.

**Client:** Fine.

**7.** In the going list that members see, a guest appears without their name, as "Mary O. + guest".

**Client:** Fine.

**8.** If a trip's date or time changes, everyone keeps their place or spot in the queue without confirming again, and everyone going or waiting is emailed.

**Client:** Fine.

**9.** After a date or time change, people with a place get a fresh reminder for the new date, even if they already had one for the old date.

**Client:** Fine.

**10.** A change to a trip's title, description or number of places sends no email, except to people who get or are offered a place because of it.

**Client:** Fine.

**11.** When an organiser raises the number of places, the new places go to the waiting list in the same way as places freed by a drop-out.

**Client:** Fine.

**12.** Members get an email confirming their own sign-up, joining the waiting list, drop-out or guest change.

**Client:** Fine.

**13.** The organisers listed as contacts for a trip are emailed when someone gives up a place in the last 24 hours, so they can phone people if needed.

**Client:** Fine.

**14.** Apart from those late drop-out notices, organisers get no emails about sign-ups, drop-outs or people moving up.

**Client:** Fine.

**15.** A new member gets a short welcome email when an organiser adds them.

**Client:** Fine.

**16.** No email goes out when a new trip is created.

**Client:** Fine.

**17.** Members can't choose to switch any emails off.

**Client:** Fine.

**18.** Members can't change their own name, phone number or email address; an organiser does it for them.

**Client:** Fine.

**19.** Any organiser can add or remove members and organisers, including the first organiser.

**Client:** Fine.

**20.** Removing, or taking organiser rights from, the only remaining organiser is refused with a plain message.

**Client:** Fine.

**21.** Adding a removed person's email address again switches their old record back on with its history, but doesn't restore the bookings they lost.

**Client:** Fine.

**22.** To load your existing members in one go, whoever runs the service can run a one-off command on a spreadsheet saved as CSV.

**Client:** Fine.

**23.** If someone asks for their details to be erased, an organiser can remove their name, email and phone, leaving an unnamed entry in past trips and the history.

**Client:** Fine.

**24.** Apart from those erasure requests, member details, trips and the history are kept indefinitely.

**Client:** Fine.

**25.** Each trip can have an optional free-text description, for things like meeting point, distance, cost and what to bring, which all members can see and which appears in the reminder.

**Client:** Fine.

**26.** Members can sign up as soon as a trip is created, with no separate opening or closing date.

**Client:** Fine.

**27.** There is no limit on how many trips or waiting lists a member can be on, even for trips at the same time.

**Client:** Fine.

**28.** Every member can join every trip, with no rules about experience, age or paid-up membership.

**Client:** Fine.

**29.** The service collects no emergency contacts, medical notes or ages, and has no special handling for under-18s.

**Client:** Fine.

**30.** The service doesn't handle payments or deposits.

**Client:** Fine.

**31.** The service doesn't record who actually turned up, or penalise late drop-outs or no-shows.

**Client:** Fine.

**32.** No member can be hidden from the going list that other members with a place see.

**Client:** Fine.

**33.** Once a trip has started, organisers can no longer change its date, time, places or title, or cancel it.

**Client:** Fine.

**34.** A cancelled trip can't be reopened, edited, joined or left, and sends no reminders; to run it after all, an organiser creates a new trip.

**Client:** Fine.

**35.** An organiser can give a reason when cancelling, which is included in the cancellation email, but it isn't compulsory.

**Client:** Fine.

**36.** Creating a trip in the past, moving one into the past, or giving it fewer than one place is refused.

**Client:** Fine.

**37.** Signing up again for a trip you're already on changes nothing and sends no email; it just tells you where you stand.

**Client:** Fine.

**38.** A member who drops out and signs up again goes to the back of the queue if the trip is full.

**Client:** Fine.

**39.** A member who already had a reminder, then drops out and rejoins the same trip, isn't sent a second one unless the date has changed.

**Client:** Fine.

**40.** No reminder or other late trip notice is sent once a trip has started, even if the server was down when it was due.

**Client:** Fine.

**41.** Guests get no emails of their own; the member who brought them gets the news for both.

**Client:** Fine.

**42.** Emails to members never include other members' names or phone numbers.

**Client:** Fine.

**43.** A name in the members' going list is the first name plus the initial of the last word, and a one-word name is shown as it is.

**Client:** Fine.

**44.** The members' history at /log also records members' own sign-ups, drop-outs, guest changes and accepted places, so that "I never dropped out" can be checked.

**Client:** Fine.

**45.** Only current organisers can be listed as a trip's contacts, and anyone removed or no longer an organiser comes off those lists.

**Client:** Fine.

**46.** Asking for a new login link doesn't cancel earlier ones, which keep working for their seven days.

**Client:** Fine.

**47.** A member can sign out on one device, or everywhere at once if a phone is lost.

**Client:** Fine.

**48.** If an email can't be sent, the service keeps retrying at intervals for 24 hours, then leaves it on the failures list without alerting anyone.

**Client:** Fine.

**49.** Emails that aren't about a particular trip have replies going to the club contact address, if one has been set.

**Client:** Fine.

**50.** Past trips, when asked for, can be seen by any member, with the same limits on names as upcoming ones.

**Client:** Fine.

**51.** Changes to the settings file or the email wording take effect without restarting the service.

**Client:** Fine.

**52.** If the settings file has a mistake when the service starts, it refuses to start and says what is wrong.

**Client:** Fine.

**53.** If an edited email template is broken, the original wording is sent instead and the problem is noted in the error file.

**Client:** Fine.

**54.** Errors are written to a file in the data folder, and nobody is automatically told if the service stops.

**Client:** Fine.

**55.** The service makes no backups itself: whoever runs it should copy the data folder daily, knowing that restoring yesterday's copy loses recent changes and may send some emails again.

**Client:** Fine.

# The names a developer sent the client, and what the client said

**1.** Setting `MAIL_SENDER` is an environment variable whose only value for now is `outbox` (write JSON files to `DATA_DIR/outbox/`), which is also the default. A real mail service would be added later as a new value.

**Client:** No. `MAIL_SENDER` should name an importable Python module with a `send(message)` function, and leaving it unset writes to the outbox. That way the club can move to a mail service by pointing the setting at a new module, without touching the rest.

**2.** In `DATA_DIR/config.json`, `late_window_hours`, `claim_hours` and `reminder_days` are whole numbers (defaults 24, 24 and 2), and `reminder_hour` is a whole hour from 0 to 23 in club time (default 9).

**Client:** Fine.

**3.** In `DATA_DIR/config.json`, `timezone` is an IANA zone name (default `Europe/London`), and `club_contact` is one email address (default `""`, meaning none).

**Client:** Fine.

**4.** New endpoint `POST /logout`, for any logged-in person, ends the current session and replies 200 `{}`.

**Client:** Fine.

**5.** New endpoint `POST /logout/all`, for any logged-in person, ends all of their own sessions and replies 200 `{}`.

**Client:** Fine.

**6.** New endpoint `DELETE /trips/{id}/guest`, for a member on the trip or an organiser passing `{"member_id"}`, removes only the guest and replies 200 with the same shape as dropout.

**Client:** Fine.

**7.** New endpoint `GET /members`, for organisers only, replies `{"members": [{"id", "email", "name", "phone", "organiser", "active"}]}`, including switched-off members.

**Client:** Fine.

**8.** New endpoint `PATCH /members/{id}`, for organisers only, takes any of `email`, `name`, `phone` and `organiser`, and replies 200 with that member in the `GET /members` shape.

**Client:** Fine.

**9.** New endpoint `POST /members/{id}/erase`, for organisers only, switches the member off, removes their name, email, phone and guest names (shown afterwards as `"Former member"`), and replies 200 `{}`.

**Client:** Fine.

**10.** Existing members are loaded with `python3 import_members.py members.csv`, using the same `DATA_DIR`. The CSV header is `name,email,phone`, addresses already present are skipped, and no welcome emails are sent.

**Client:** Fine.

**11.** The optional free-text trip field is `description`, accepted by `POST /trips` and `PATCH /trips/{id}`, returned on every trip, and `""` by default.

**Client:** Fine.

**12.** `POST /trips/{id}/cancel` accepts an optional `{"reason": "..."}`, and every trip has `cancelled` (true or false) and `cancel_reason` (text, `""` if none).

**Client:** Fine.

**13.** `PATCH /trips/{id}` takes `contacts` as an array of organiser member IDs, and trips return `contacts` to everyone as `[{"member_id", "name"}]`.

**Client:** Fine.

**14.** Every returned trip also has `waiting_count`, the number of places wanted by people on the waiting list, counting guests.

**Client:** No. Members aren't shown how long the waiting list is, only their own position. Only organisers get the waiting count.

**15.** Every returned trip also has `you`: `{"status": "going" | "waiting" | "none", "position": number or null, "guest_name": text or null, "offer_expires_at": UTC time or null, "can_accept": true or false}`.

**Client:** Call it `me`, not `you`, and the status can be "going", "waiting", "offered" or "none". It has `position` when they're waiting. A member needs to see when they've been offered a place.

**16.** The `going` list shown to a member with a place is an array of strings such as `["Mary O.", "Sam T. + guest"]`. Members without a place get no `going` field.

**Client:** Make `going` a list of objects like `{"name": "Mary O."}` rather than plain strings, with "+ guest" in the name where there is one.

**17.** In the organiser's `going` and `waiting` lists, each entry also has `guest_name` (text or null), and `waiting` entries have `offer_expires_at` (UTC time or null).

**Client:** Fine.

**18.** `GET /trips?past=true` includes past trips as well as upcoming ones, all sorted by `starts_at`, earliest first.

**Client:** Fine.

**19.** `POST /trips/{id}/dropout` replies `{"status": "none"}`, and `POST /trips/{id}/accept` replies `{"status": "going"}`.

**Client:** Fine.

**20.** `PATCH /trips/{id}` and `POST /trips/{id}/cancel` reply with the full trip, and `DELETE /members/{id}` replies `{}`.

**Client:** Fine.

**21.** A refused request has the body `{"error": "plain English message"}`, with status 400 (bad input), 401 (not logged in), 403 (not allowed), 404 (not found) or 409 (conflicts with the current state).

**Client:** The field should be `message`, not `error`. It should be a full plain sentence a member could read, because the screens will show it as it is.

**22.** A login request over the limit of 3 per hour still replies 200 `{}`, the same as any other, and sends nothing.

**Client:** Fine.

**23.** `GET /log`, for organisers only, replies `{"entries": [{"at", "actor_id", "actor_name", "action", "trip_id", "member_id", "details"}]}`, oldest first, where `details` is an object and IDs that don't apply are null.

**Client:** No. It should be `{"log": [{"at", "by", "action", "member", "trip_id"}]}`, with `by` and `member` as email addresses. Someone checking "I never dropped out" needs to see who it was.

**24.** Log `action` values are `signup`, `dropout`, `accept`, `guest_add`, `guest_remove`, `trip_create`, `trip_update`, `trip_cancel`, `member_add`, `member_update`, `member_remove` and `member_erase`.

**Client:** Fine.

**25.** `GET /mail/failures`, for organisers only, replies `{"failures": [{"id", "to", "subject", "kind", "first_failed_at", "attempts", "last_error", "retrying"}]}`.

**Client:** Fine.

**26.** Every outbox file also has `reply_to`, an array of addresses, which is empty when there is no contact to use.

**Client:** Fine.

**27.** The mail `kind` values besides `login` and `reminder` are `welcome`, `signed_up`, `waitlisted`, `dropped_out`, `guest_changed`, `promoted`, `offer`, `place_free`, `trip_changed`, `trip_cancelled` and `late_dropout`.

**Client:** Fine.

**28.** Each kind of mail has its wording in `templates/<kind>.txt` (for example `templates/place_free.txt`), with a first line `Subject: ...`, a blank line, then the body.

**Client:** Fine.

**29.** Template placeholders are written `{member_name}`, `{trip_title}`, `{trip_time}`, `{description}`, `{guest_name}`, `{position}`, `{deadline}`, `{reason}` and `{link}`, each available only where it applies.

**Client:** Fine.

**30.** Errors are written to `DATA_DIR/errors.log`.

**Client:** Fine.
