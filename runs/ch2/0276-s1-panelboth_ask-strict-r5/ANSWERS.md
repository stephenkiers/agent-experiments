# Questions put to the client, and the client's answers

**Q1.** When a going member drops out of a full trip, or an organiser raises the places, should waiting people be promoted automatically in order and emailed (no action needed from them), or should an organiser approve each promotion?

**A.** Automatically, in order, and they're emailed. It's fair and it's no work for the organiser. Raising the places works the same way: the people waiting move up by the normal rules, with mail.

**Q2.** If an organiser lowers a trip's places below the number already going, should existing members keep their places (and only new sign-ups stop), or should the latest sign-ups be bumped back to the waiting list (with emails), or should the change be refused?

**A.** Nobody is removed. The trip is just over-full and takes no more sign-ups, and the organiser sorts it out. The tool doesn't throw anyone off a trip by itself.

**Q3.** How long should a login link stay valid, and should it be single-use (and should requesting a new link invalidate the old one)?

**A.** Seven days, and it can be used more than once. Members open mail days late and click twice, and nothing here is worth stealing. I haven't thought about whether a new link should cancel the old one. Your call.

**Q4.** How long should a session last before the member must log in again, and should logging out or deleting a member end it immediately?

**A.** Ninety days. A member who's taken out of the club isn't deleted, they're switched off, and they can't log in any more. I haven't thought about logging out. Your call.

**Q5.** If an unknown, non-member or deleted email asks for a login link, should we reply 200 as normal and send nothing (so outsiders cannot tell who is a member), or refuse? Can anyone get a link or only members already added by an organiser?

**A.** Give exactly the same reply whether or not the address belongs to a member, and send nothing to a stranger. Otherwise anyone can find out who's in the club. Only people an organiser has added as members can log in. Nobody registers themselves.

**Q6.** Should repeated login requests be rate-limited per email and per client (e.g. 5 per hour) to prevent email flooding and token guessing?

**A.** At most 3 links per email address per hour, and that counts addresses that aren't members too. After that no mail goes out, but the reply looks the same. I haven't thought about a limit per client. Your call.

**Q7.** When a trip is cancelled, should everyone going and waiting be emailed, and should signing up to a cancelled trip be refused?

**A.** Yes, everyone signed up or waiting gets an email. A trip that vanishes makes people phone. I haven't thought about sign-ups to a cancelled trip. Your call.

**Q8.** Should cancelled trips (and past trips) still appear in GET /trips (marked cancelled), or be hidden? Can a cancelled trip ever be reinstated?

**A.** Cancelled trips stay in the list, marked `"cancelled": true`. Past trips are left out unless someone asks for them. I haven't thought about reinstating a cancelled trip. Your call.

**Q9.** How long before a trip should the reminder be sent (e.g. 24 or 48 hours), should there be more than one reminder, and might this lead time vary per trip or club later?

**A.** One reminder, 2 days before, at 09:00 club time. Two days leaves time to fill a freed place before the last 24 hours start. The numbers go in `config.json` as `reminder_days` and `reminder_hour`, because the committee will argue about them. I haven't thought about it varying per trip.

**Q10.** Should reminders go only to people going, or also to those on the waiting list?

**A.** Only people with a place. And it tells them how to drop out.

**Q11.** If a trip's start time is changed, should going and waiting members be emailed, and should the reminder be rescheduled to the new time (and sent only once per person even if the time is edited)?

**A.** I haven't thought about that. Your call.

**Q12.** If someone signs up or is promoted after the reminder time has already passed (but before the trip starts), should they still get a reminder straight away? Should trips created less than the lead time before start skip the reminder?

**A.** Yes, they get the reminder straight away, once. That covers trips made at short notice too, so nobody with a place goes without one.

**Q13.** If the server is down or restarts, must all data (trips, signups, waiting lists, sessions, login tokens, pending reminders) survive, and should reminders missed during downtime still be sent on restart as long as the trip hasn't started?

**A.** A sign-up that was confirmed has to survive the server being killed, because a lost sign-up strands someone. Each reminder goes out exactly once, even across a restart or a clock jump past the reminder time.

**Q14.** When an organiser deletes a member, should they be removed from all upcoming trips (with waiting people promoted and emailed) and logged out immediately?

**A.** They're switched off, not deleted, and they can't log in any more. Their places on future trips are freed and passed on to the people waiting by the normal rules. The removed member doesn't get an email.

**Q15.** When a member is deleted, should their personal data (name, phone) be erased, or kept for records, and should past trip history keep their name?

**A.** Kept. They're switched off, not deleted, and past trips still show them, because the club wants its trip history.

**Q16.** Can organisers create other organisers or demote them (or is the flag only set when creating a member), and can an organiser delete themselves or the last remaining organiser?

**A.** I haven't thought about that. Your call.

**Q17.** Should members be able to sign up only for trips that are not cancelled and have not yet started, and should dropping out after the trip starts (or within a cut-off before it) be refused?

**A.** Nobody can sign up once a trip has started. Dropping out after the start is refused with a plain message saying the trip has started, and they still show as going. I haven't thought about cancelled trips or a cut-off before the start. Your call.

**Q18.** If a member signs up for a trip they are already going on or waiting for, or drops out when not signed up, should that be an error or just return the current status?

**A.** Not an error. It succeeds with a 200 and returns their current state, including whether they're waiting and their position. They click twice, and an error makes them phone.

**Q19.** Can members see who else is going or waiting on a trip (names only), or only organisers? Should phone numbers be visible to organisers only?

**A.** A member who has a place sees the others going by first name and initial, like "Mary O.". A member without a place only sees how many are going. Members never see who's waiting. Full names and phone numbers are for organisers only, so phone numbers don't get around.

**Q20.** Should GET /trips show each member their own status (going/waiting/position) on every trip?

**A.** When a member reads a trip they see their own state under `me`: going, waiting with their own position, offered, or none. They aren't shown how long the waiting list is. I haven't thought about it for every trip in the list. Your call.

**Q21.** Should organisers be able to sign up for trips and join waiting lists like other members, and add or remove a specific member from a trip on their behalf?

**A.** Yes, an organiser can sign a member up or drop them out on their behalf by passing `member_id`, and the member gets an email. Some members phone. I haven't thought about organisers signing up for themselves. Your call.

**Q22.** If a member drops out and signs up again, do they go to the back of the waiting list (or get a place if free)? Is there any limit on repeat sign-ups, number of trips per member, or overlapping trips?

**A.** They go to the back. I haven't thought about any other limits. Your call.

**Q23.** Should email addresses be matched case-insensitively and be unique across members, with adding a duplicate refused? Should organisers be able to edit a member's details later?

**A.** Yes. Addresses are compared ignoring case and spaces, every member has their own, and a second member with the same address is refused. I haven't thought about editing details later. Your call.

**Q24.** Should members get confirmation emails for their own signup and dropout, and should waiting people be emailed when their position changes, or only emails for changes they didn't cause?

**A.** I haven't thought about that. Your call.

**Q25.** What should happen if an organiser sets places to 0 or negative, a start time in the past, or a blank title: refuse with an error?

**A.** I haven't thought about that. Your call.

**Q26.** Is it acceptable that emails contain only minimal personal details (trip title and time, not other members' names or phones)?

**A.** I haven't thought about that. Your call.

**Q27.** Do you need an audit log of organiser actions (who deleted a member, cancelled a trip), and who may read it?

**A.** Yes. Anything an organiser does for someone else or to a trip is recorded with who and when, and organisers can read it at `GET /log`. When a member says "I never dropped out", someone has to be able to check.

**Q28.** Should data files be readable only by the server's user, with login tokens stored hashed?

**A.** That's up to you.

**Q29.** Should login link lifetime, session lifetime and single-use be fixed defaults I choose, configurable via environment variables?

**A.** The numbers are 7 days for the link, reusable, and 90 days for staying logged in. I haven't thought about making those configurable. Your call.

**Q30.** Should the server clean up old data (outbox files, old trips, expired tokens) or keep everything forever given about 200 members?

**A.** I haven't thought about that. Your call.

**Q31.** Should email wording and triggers be editable by you without code changes (e.g. a templates file)?

**A.** Yes, the wording. Put it in a `templates/` folder, one file per kind of mail, so the secretary can reword them without touching code. I haven't thought about the triggers.

**Q32.** Might you later want other notification channels (SMS, push, WhatsApp), so notification sending should be a pluggable layer?

**A.** How mail is sent should be swappable by a setting, `MAIL_SENDER`, naming a Python module with `send(message)`, because the club will move to a mail service later. I haven't thought about other channels.

**Q33.** Will more member fields (emergency contact, dietary needs, membership expiry) likely be added later, so members should be stored flexibly?

**A.** I haven't thought about that. Your call.

**Q34.** Might trips later gain more fields (location, difficulty, price, description, end time, meeting point) that should be returned and editable without reworking storage?

**A.** I haven't thought about that. Your call.

**Q35.** Might sign-up rules later vary per trip (guests, members-only, opening/closing times, per-member limits, priority), or is first-come-first-served always the rule?

**A.** First come, first served. I haven't thought about it varying per trip.

**Q36.** Is the organiser role likely to grow into finer roles later (e.g. trip leader managing only own trips), or is it always yes/no?

**A.** Any organiser can do anything on any trip. I haven't thought about finer roles.

**Q37.** Should storage sit behind a simple layer so you could later move from files to a database like SQLite without changing the endpoints?

**A.** That's up to you.

**Q38.** Do you expect future screens to need extra endpoints (e.g. 'my trips', member list, editing own profile), so the API should be versioned or kept extensible?

**A.** That's up to you.

**Q39.** Is the club expected to grow well beyond 200 members or to run multiple clubs from one service, or is a single club fine?

**A.** It's for our club, about 200 members. I haven't thought beyond that.

**Q40.** Which time zone is 'club time' for the 09:00 reminder (for example Europe/London), and should it follow daylight saving changes?

**A.** The club's own time zone, set once in `config.json` as `timezone` with an IANA name, and `Europe/London` if it isn't set. Yes, it follows summer time, because 9:00 has to mean 9:00 on the clock everyone here is looking at.

**Q41.** Is 'offered' a real state in `me`, such as a place held while the member confirms, or should it be left out so `me` only returns going, waiting or none, given that promotion is automatic? If a member was promoted but is no longer eligible (trip cancelled or started), should the offer be lost silently? My default: 'offered' is unused and the offer is lost silently.

**A.** 'Offered' is a real state. In the last 24 hours before a trip, a freed place isn't given out automatically. Everyone waiting is emailed and the first to accept with `POST /trips/{id}/accept` gets it, because someone moved up an hour before may never see the email. The offer stays open until the trip starts, so it isn't lost before then, and a cancelled trip still emails everyone who was waiting.

**Q42.** If an organiser signs a member up for a full trip, should the member go on the waiting list like anyone else, or can the organiser force a place even if it makes the trip over-full?

**A.** They go on the waiting list like anyone else. It's first come, first served. I haven't thought about letting an organiser force a place. Your call.

**Q43.** Should an organiser be able to make an existing member an organiser, or demote one, after creation (via PATCH /members/{id} or similar), and may an organiser switch off themselves or the last remaining organiser? My default: the organiser flag is set only at creation, and an organiser cannot switch off themselves or the last organiser.

**A.** I haven't thought about that. Your call.

**Q44.** If a switched-off member rejoins the club later, should an organiser be able to switch them back on with the same email and history, or should they be re-added as a new member (which currently looks like a duplicate email)?

**A.** I haven't thought about that. Your call.

**Q45.** Should switching off a member immediately invalidate their existing sessions (90 days) and login links, so a removed member's token stops working at once and any request with an existing session gets a 401? My default: yes.

**A.** Yes. A member taken out of the club is switched off, and they can't log in any more.

**Q46.** Is it acceptable that sign-up is refused in these cases: organiser-on-behalf sign-up by member_id for a switched-off member (refused), a member passing member_id for someone else (403), and signing up to a cancelled trip (4xx)? My default: yes to all.

**A.** A member passing `member_id` for someone else is refused, because only an organiser can act for another member. I haven't thought about an organiser signing up a switched-off member. Your call. I haven't thought about sign-ups to a cancelled trip either. Your call.

**Q47.** If an email can't be sent (for example the future mail service is down), should the server keep retrying until it goes through, even if it arrives hours late, or give up after a while and record the failure somewhere an organiser can see it?

**A.** The action still goes through, because a sign-up must not be lost just because the mail service is down. The failed mail is kept, and organisers can list the failures at `GET /mail/failures`. I haven't thought about retrying. Your call.

**Q48.** Who may see members' contact details? Should organisers see every member's email and phone in any endpoint beyond trip going/waiting lists (e.g. an organiser-only member list), while members never see anyone else's email or phone? Should emails to members (login, sign-up, promotion, reminders) contain only the trip title, time and how to drop out, never other members' names or phones? My default: yes to both.

**A.** Full names and phone numbers are for organisers only, so phone numbers don't get around. Members never see anyone else's. I haven't thought about an organiser member list. Your call. I haven't thought about what goes in the emails either. Your call.

**Q49.** Should organisers be able to see a switched-off member's past trip history with their name and phone still shown, while ordinary members never see switched-off members' details beyond the first name and initial on trips they attend? My default: yes.

**A.** Yes. Past trips still show them, because the club wants its trip history. Organisers see them in full as with anyone, and members see first name and initial.

**Q50.** Should GET /log be visible to all organisers, and should it record login requests or only organiser actions on other people and trips? Should the outbox files and audit log be kept indefinitely (they contain member emails) or pruned after some period? My default: all organisers can read it, it records organiser actions only with no tokens or session values, and it is kept indefinitely, with only expired tokens and sessions pruned.

**A.** All organisers can read it at `GET /log`. It records anything an organiser does for someone else or to a trip, with who and when. I haven't thought about logging login requests. I haven't thought about how long to keep things either. Your call.

**Q51.** Should requesting a new login link invalidate earlier unused links for that address? My default: no, all links stay valid for their 7 days (the rate limit of 3 per hour already caps them).

**A.** I haven't thought about that. Your call.

**Q52.** Should the server keep data files, login tokens and sessions readable only by its own user (mode 0600/0700) with tokens stored only as hashes? My default: yes.

**A.** That's up to you.

**Q53.** Should the server limit abuse by capping failed /login attempts per client address (my default: 20 per minute, though tokens are 256-bit random) and capping request body size and field lengths for title, name and phone (my default: 64 KB and sensible limits)?

**A.** I haven't thought about that. Your call.

**Q54.** Should the server accept requests only from 127.0.0.1 with no CORS headers, leaving HTTPS and cross-origin policy to whoever builds the screens and the reverse proxy? My default: yes, no CORS headers for now.

**A.** That's up to you.

**Q55.** If the volunteer who runs this steps down or the organisers change, who should be able to take over running the service (restart it, back up and restore DATA_DIR, change config.json), and should there be a documented backup/restore and handover procedure?

**A.** I haven't thought about who takes it over. Your call. For backup, an organiser can take everything out as one JSON file at `GET /export`, and a new server can start from that file with `IMPORT_FILE`, because the club must be able to leave.

**Q56.** When the club moves to a real mail service, should mail that was written to the outbox or failed before the switch be re-sent through it, and may the new service need extra fields (sender address, reply-to, HTML body) beyond to/subject/body/kind?

**A.** I haven't thought about re-sending old mail. Your call. The mail stays plain text with no HTML, and replies go to the trip's contacts as a `reply_to` list, because members reply and a person must get it. The `MAIL_SENDER` module's `send(message)` gets the same dict that would have gone to the outbox.

**Q57.** Within two years will the screens, a mobile app, or another system (a membership database, a website calendar, payments) call this API, and do they need things like a way to list members, export trips and signups as CSV/JSON, or a stable versioned API?

**A.** I haven't thought about what else might call it, or about a members list. Your call. Organisers can take everything out as one JSON file at `GET /export`. Versioning the API is up to you.

**Q58.** If the club grows past 200 members, runs many more trips per year, or splits into sections or branches, should this one service still serve them, and what is the largest numbers (members, trips, signups per trip) it must handle comfortably?

**A.** It's for our club, about 200 members. I haven't thought beyond that.

**Q59.** Will you want to bring in existing members and past trips from a spreadsheet or old system, and later export everything the club holds so it can leave this service without losing history?

**A.** I haven't thought about bringing in the old spreadsheet. Your call. Taking everything out, yes: one JSON file from `GET /export`, including the organiser log and the failed mail, and a new server starts from it with `IMPORT_FILE`. The club has to be able to leave without losing anything.

**Q60.** Does the club have to meet data-protection rules (such as GDPR) now or later, meaning members could ask to see or erase their data, and how long should switched-off members' names, phones and emails be kept before they are anonymised?

**A.** I haven't thought about data-protection requests or how long to keep switched-off members' details. Your call.

**Q61.** Might members eventually need other ways to log in or be reached, such as changing their email address, a shared family email, SMS, or a login that does not rely on email links?

**A.** How a member is identified should be swappable by a setting, `AUTH=header`, trusting the `X-Member-Email` header, because the national association plans one login for all clubs. A shared family email doesn't work: every member has their own address, and a second member with the same one is refused. I haven't thought about changing addresses or SMS. Your call.

**Q62.** Should the sign-up rules (e.g. members-only vs guests, sign-up opening times, per-trip limits, priority for certain members) be something an organiser can change per trip later, and should trips be able to carry extra details like location, price or difficulty that the screens need to show?

**A.** First come, first served. I haven't thought about rules varying per trip, or about extra trip details. Your call.

# The plan a developer sent the client, and what the client said

**1.** If someone asks for a login link too many times in an hour (3 is the limit), the reply still looks like normal success, but no mail is sent, and this applies to strangers' addresses as well.

**Client:** Fine.

**2.** Asking for a new login link does not cancel the earlier ones. Every link stays good for its full 7 days.

**Client:** Fine.

**3.** A login link that is unknown, mistyped or older than 7 days is refused with 401 and a plain message saying to ask for a new link.

**Client:** Fine.

**4.** If one client makes more than 20 failed login attempts in a minute, further attempts are refused with 429 until the minute is up.

**Client:** Fine.

**5.** Logging out is available at POST /logout. It ends only the session being used, and the member's login links keep working.

**Client:** Fine.

**6.** A missing, expired or switched-off session gets 401. A member who calls an organiser-only action gets 403.

**Client:** Fine.

**7.** Requests bigger than 64 KB are refused with 413. A title over 200 characters, a name over 100, a phone number over 40 or an email over 254 is refused with 400.

**Client:** Fine.

**8.** Every refusal comes back as JSON of the form {"error": "plain message"}, with 400 for bad input, 401 or 403 for who you are, 404 for something that doesn't exist and 409 for something the trip's state doesn't allow.

**Client:** Call the field `message`, not `error`. Every refusal has a `message` that a member could read, written as a full plain sentence, because the screens will show it exactly as it comes.

**9.** The first organiser, from ORGANISER_EMAIL, is created on the first start with the email as their name and no phone. Restarting never creates them twice.

**Client:** Fine.

**10.** The organiser flag is set only when a member is added. Nobody can be promoted or demoted later.

**Client:** Fine.

**11.** An organiser cannot switch off themselves or the last remaining organiser. This is refused with 409.

**Client:** Fine.

**12.** Switching off a member who is already switched off, or who is not a member, does nothing harmful. The first returns 200 and the second returns 404.

**Client:** Fine.

**13.** Switching off a member also ends all their sessions and login links. Their places and waiting spots on trips that haven't started are removed, and the trips they had a place on pass the freed places on by the normal rules. Trips that have already started keep them listed.

**Client:** Fine.

**14.** Organisers can edit a member's name, phone and email at PATCH /members/{id}. The email is checked for duplicates the same way as when adding.

**Client:** Fine.

**15.** An organiser can see every member, with email, phone, organiser flag and whether they're switched off, at GET /members. Members cannot use it.

**Client:** Fine.

**16.** A switched-off member can be switched back on by an organiser at POST /members/{id}/reactivate, keeping the same email and history. Adding them again as a new member is still refused as a duplicate.

**Client:** Fine.

**17.** A trip must have a non-blank title, a start time in the future and at least 1 place. Anything else is refused with 400. The same checks apply when editing.

**Client:** Fine.

**18.** A trip that has started or been cancelled cannot be edited, and the refusal is 409.

**Client:** Fine.

**19.** A cancelled trip cannot be reinstated. Cancelling it a second time returns 200 and sends no more mail.

**Client:** Fine.

**20.** When a cancelled trip's people are emailed, they stay on the trip's records so the history is kept, but no reminders go out and no further changes are possible.

**Client:** Fine.

**21.** Signing up to a cancelled trip is refused with 409 and a message saying the trip is cancelled. Dropping out of a cancelled trip is refused the same way.

**Client:** Fine.

**22.** Signing up or dropping out for an unknown trip is a 404.

**Client:** Fine.

**23.** Signing up to a trip that has started is refused with 409 and a message saying it has started. There is no cut-off before the start for dropping out.

**Client:** Fine.

**24.** Organisers can sign themselves up for trips and join waiting lists like any member.

**Client:** Fine.

**25.** An organiser acting for a member who is switched off or doesn't exist is refused, with 409 and 404 respectively.

**Client:** Fine.

**26.** A member who passes their own member_id gets the normal result. Passing anyone else's gets 403.

**Client:** Fine.

**27.** Waiting positions start at 1 for the next person in line, and everyone behind moves up when someone ahead leaves.

**Client:** Fine.

**28.** A member who drops out while waiting just leaves the list. If they sign up again they join the back.

**Client:** Fine.

**29.** In the last 24 hours, a free place is offered rather than given. If a trip has a free place and nobody waiting, a new sign-up gets it straight away. If people are waiting, a new sign-up joins the back of the list and can accept like the others.

**Client:** Fine.

**30.** Accepting an offer when the place has already gone, or when you are not waiting for that trip, is refused with 409 and a plain message. Accepting when you already have a place just returns your current state.

**Client:** Fine.

**31.** Members who accept an offer and get the place are taken off the waiting list. The others stay waiting, in the same order, and their offer carries on for any further free places.

**Client:** Fine.

**32.** The 'offered' mail goes to everyone waiting once each time a place frees up in the last 24 hours, and says that the first to accept gets it.

**Client:** Fine.

**33.** A member's own confirmation mail is sent when they sign up (saying whether they're going or waiting and at what position) and when they drop out. Pressing the button twice sends no second mail.

**Client:** Fine.

**34.** People waiting are not emailed when their position changes, only when they are promoted or offered a place, or the trip is cancelled or its time changes.

**Client:** Fine.

**35.** When an organiser signs someone up or drops them out, the member gets the same mail as if they had done it themselves, with a line saying an organiser did it.

**Client:** Fine.

**36.** When a trip's start time is changed, everyone going and waiting is emailed the new time. The reminder moves to the new time, and nobody gets two reminders for the same trip.

**Client:** Fine.

**37.** If a reminder has already been sent and the start time then changes, there is no second reminder. If the change puts the reminder time in the past and none was sent, the people going get it straight away.

**Client:** Fine.

**38.** The reminder goes out at 09:00 club time on the date two days before the trip's start date in club time, and the number of days and the hour come from config.json.

**Client:** Fine.

**39.** Mail contains only the trip title, its time and how to drop out. It never shows other members' names or phones. A login mail also says the link works for 7 days.

**Client:** Fine.

**40.** Every mail carries a reply_to list holding the email addresses of all organisers who are switched on.

**Client:** No, not all organisers. Replies go to the trip's own contacts, set as `contacts` with `PATCH /trips/{id}`, and that list starts with the organiser who made the trip. If no contact is left, `reply_to` goes to the `club_contact` address in the config.

**41.** Each kind of mail has one text file in templates/. If a file is missing, built-in wording is used instead, so the server still starts.

**Client:** Fine.

**42.** If config.json is missing or incomplete, the defaults are used: reminder 2 days before at 09:00, and timezone Europe/London.

**Client:** Fine.

**43.** A member who has a place sees the others going as first name and initial, such as "Mary O.". A one-word name is shown as it is. Switched-off members who were on the trip are shown the same way.

**Client:** Fine.

**44.** In a trip list or trip view, each member sees their own state under `me` on every trip. A member who is on a trip sees the going names, and everyone sees places and places_taken. Nobody who isn't an organiser sees the length of the waiting list.

**Client:** Fine.

**45.** An organiser's view of a trip has the full name and phone of everyone going and waiting, and the cancelled flag. places_taken counts only people going.

**Client:** Fine.

**46.** GET /trips lists trips in order of start time. Trips that have started are left out unless asked for with ?past=1, and a trip that has started can always be fetched by its id.

**Client:** Fine.

**47.** A mail that can't be sent is not retried. It is kept with its recipient, subject, time and the error at GET /mail/failures, which only organisers can read, and the action that caused it still goes through.

**Client:** Fine.

**48.** Mail that was already written or failed before the club switches to a new mail service is not re-sent.

**Client:** Fine.

**49.** The organiser log at GET /log shows newest first, each entry with who, when and what, covering member changes, switch-offs, trip changes and cancellations, and sign-ups and drop-outs done for someone else. It never holds tokens or sessions, and it is kept forever.

**Client:** Fine.

**50.** The outbox files and the log are kept forever. Only expired login links and sessions are cleared out.

**Client:** Fine.

**51.** A switched-off member's name, phone and email are kept indefinitely and are not anonymised. Anything the club is asked to remove can be handled by hand.

**Client:** Fine.

**52.** Before the server answers a sign-up, drop-out or other change, it has been saved to disk, so a killed server loses nothing that was confirmed.

**Client:** Fine.

**53.** Data files and folders are readable only by the server's own user, and login links and sessions are stored only as hashes.

**Client:** Fine.

**54.** The server listens only on 127.0.0.1 and sends no CORS headers. HTTPS and cross-origin access are left to whoever builds the screens.

**Client:** Fine.

**55.** With AUTH=header, a request whose X-Member-Email names no member, or a switched-off member, is refused with 401. The login endpoints are not used in that mode.

**Client:** Fine.

**56.** If IMPORT_FILE is given but DATA_DIR already holds data, the server refuses to start rather than overwrite anything.

**Client:** Fine.

**57.** GET /export is for organisers only. It includes members, trips, sign-ups, the organiser log and the failed mail, but not login links or sessions.

**Client:** Fine.

**58.** The API has no version number in its paths. New things are added as new endpoints, and existing ones keep working.

**Client:** Fine.

# The names a developer sent the client, and what the client said

**1.** Setting: config.json lives in the repository root next to server.py and is read at startup. Any key that is missing falls back to its default.

**Client:** No, `config.json` lives in the data folder, at `DATA_DIR/config.json`, and it's read at start. Missing keys falling back to their defaults is fine.

**2.** Setting: config.json key `club_contact` is an email address string. It has no default. If it is unset and a trip has no contacts left, `reply_to` is an empty list.

**Client:** Fine.

**3.** Setting: environment variable `AUTH` takes `link` or `header`. The default is `link`, which means the login-link flow.

**Client:** Fine.

**4.** Setting: environment variable `MAIL_SENDER` is a Python module name. The default is unset, which means mail is written to DATA_DIR/outbox/. When it is set, `send(message)` is called instead of writing the file, and a raised exception counts as a failed mail.

**Client:** Fine.

**5.** Setting: environment variable `IMPORT_FILE` is a path to a file in the GET /export format. It has no default. It is used only when DATA_DIR holds no data.

**Client:** Fine.

**6.** Setting: the login link lifetime (7 days), session lifetime (90 days), login-request limit (3 per email per hour), failed-login limit (20 per client per minute) and body limit (64 KB) are fixed constants in the code, not settings.

**Client:** Fine.

**7.** Mail templates: the files are templates/<kind>.txt, with kinds `login`, `reminder`, `signup`, `dropout`, `promoted`, `offered`, `cancelled` and `rescheduled`. The first line is `Subject: ...`, then a blank line, then the body. Placeholders are `{title}`, `{starts_at}`, `{status}`, `{position}`, `{actor_note}`, `{link}` and `{dropout_instructions}`, and a placeholder that doesn't apply to a kind becomes empty.

**Client:** Fine.

**8.** Mail kinds: the values are `login`, `reminder`, `signup`, `dropout`, `promoted`, `offered`, `cancelled` and `rescheduled`. Mail sent when an organiser acts for a member uses `signup` or `dropout` with a line saying an organiser did it.

**Client:** Fine.

**9.** Mail message: each outbox file and each dict passed to `send` has exactly `to`, `subject`, `body`, `kind` and `reply_to` (a list of addresses). The outbox file name is `<sequence>-<kind>.json`.

**Client:** Fine.

**10.** Storage: all state is saved in DATA_DIR/state.json, written to a temporary file, fsynced and renamed before any reply. The DATA_DIR folder is mode 0700 and files are 0600. Login tokens and sessions are stored as SHA-256 hashes.

**Client:** Fine.

**11.** All ids are integers. All times in replies are ISO 8601 UTC ending in `Z`.

**Client:** Not UTC. Every time we send or show should be in the club's own time zone, the `timezone` in `config.json`, so that 9:00 means 9:00 here.

**12.** Endpoint: POST /login/request replies 200 `{"ok": true}` for every address, whether or not it belongs to a member or is rate-limited.

**Client:** Fine.

**13.** Endpoint: POST /logout, any logged-in member, replies 200 `{"ok": true}`.

**Client:** Fine.

**14.** Endpoint: POST /login with a bad token replies 401. When the failed-login limit is hit it replies 429 with the usual `message` body and a `Retry-After` header in seconds.

**Client:** Fine.

**15.** Refusal body: every refusal is `{"message": "<full plain sentence>"}` and nothing else. A missing or bad session is 401, a wrong role is 403, an unknown thing is 404, a state conflict is 409 and bad input is 400.

**Client:** Fine.

**16.** Auth: with AUTH=header the `Authorization: Bearer` header is not used. Every request is authenticated by `X-Member-Email`, and /login/request, /login and /logout answer 404.

**Client:** Fine.

**17.** Member: a member has `id`, `name`, `email`, `phone`, `organiser` and `active`, where `active` is false for a switched-off member. The email is stored trimmed and lower-cased.

**Client:** Fine.

**18.** Endpoint: POST /members accepts `phone` as optional (default empty string) and `organiser` as optional (default false). It requires `email` and `name`, and a duplicate email is refused with 409.

**Client:** Fine.

**19.** Endpoint: GET /members, organiser only, replies 200 `{"members": [{"id", "name", "email", "phone", "organiser", "active"}]}` ordered by id, including switched-off members.

**Client:** Fine.

**20.** Endpoint: PATCH /members/{id}, organiser only, accepts any of `name`, `phone` and `email` and replies 200 with the member object. A duplicate email is 409, and an unknown id is 404.

**Client:** Fine.

**21.** Endpoint: DELETE /members/{id} replies 200 `{"id": ..., "active": false}`. Refusing to switch off oneself or the last organiser is 409. POST /members/{id}/reactivate, organiser only, replies 200 with the member object.

**Client:** Fine.

**22.** Trip fields everywhere: a trip also has `cancelled` (boolean) and `me`, which is `{"status": "going"|"waiting"|"offered"|"none", "position": n}`. `position` appears only when the status is `waiting` or `offered`, and a member sees `me` only for themselves.

**Client:** Fine.

**23.** Trip view for a member who has a place: an extra `going` list of strings such as "Mary O.". A member without a place gets no `going` key, and members never get `waiting`.

**Client:** Make each entry in `going` an object, not a bare string: `{"name": "Mary O."}`.

**24.** Trip view for an organiser: `going` and `waiting` are the objects the contract gives, plus `contacts`, a list of email addresses. GET /trips list items never carry `going`, `waiting` or `contacts`.

**Client:** `contacts` should be a list of the organisers' member ids, not email addresses.

**25.** Endpoint: POST /trips also accepts optional `contacts` (list of email addresses), which defaults to the creating organiser's email. PATCH /trips/{id} accepts `contacts` the same way, and an address that is not an organiser is refused with 400.

**Client:** `contacts` holds organiser member ids, not email addresses. It starts as the id of the organiser who made the trip and is changed with `PATCH /trips/{id}`.

**26.** Endpoint: POST /trips/{id}/cancel replies 200 with the trip. PATCH /trips/{id} replies 200 with the trip. The second cancel replies 200 with the trip and sends no mail.

**Client:** Fine.

**27.** Endpoint: GET /trips replies `{"trips": [...]}` ordered by `starts_at`. `?past=1` includes trips that have started, and without it they are left out.

**Client:** Fine.

**28.** Endpoint: POST /trips/{id}/signup and /dropout accept an optional `member_id` (integer). A member passing someone else's id gets 403, and an organiser acting for a switched-off member gets 409.

**Client:** Fine.

**29.** Signup reply: `{"status": "going"}` or `{"status": "waiting", "position": n}`. When the trip is inside the last 24 hours and the member is waiting, the waiting reply also has `"offered": true`.

**Client:** Fine.

**30.** Dropout reply: 200 `{"status": "none"}`, also when the member was not signed up.

**Client:** Fine.

**31.** Endpoint: POST /trips/{id}/accept, any member, accepts an optional `member_id` under the same rules as signup. It replies 200 `{"status": "going"}` on success or when the member already has a place, and 409 when the place is gone or they are not waiting.

**Client:** Fine.

**32.** Endpoint: GET /log, organiser only, replies 200 `{"entries": [...]}` newest first. Each entry is `{"id", "at", "actor_id", "actor_name", "action", "target_type", "target_id", "detail"}`, where `target_type` is `member` or `trip`.

**Client:** Make it `{"log": [...]}`, with each entry holding `at`, `by`, `action`, `member` and `trip_id`. `by` and `member` are email addresses, so whoever reads it can see at once who did what to whom.

**33.** Log actions: the values of `action` are `member_added`, `member_updated`, `member_switched_off`, `member_reactivated`, `trip_created`, `trip_updated`, `trip_cancelled`, `signup_for_member`, `dropout_for_member` and `accept_for_member`.

**Client:** Fine.

**34.** Endpoint: GET /mail/failures, organiser only, replies 200 `{"failures": [{"to", "subject", "kind", "body", "reply_to", "failed_at", "error"}]}` with the oldest first.

**Client:** Fine.

**35.** Endpoint: GET /export, organiser only, replies 200 with `{"format": 1, "exported_at", "members", "trips", "log", "mail_failures"}`. Each trip carries its sign-ups in order, its `contacts`, `cancelled` and whether the reminder was sent. Sessions and login links are not included.

**Client:** Fine.

**36.** Endpoint: GET /health replies 200 `{"status": "ok"}`.

**Client:** Fine.

**37.** Limits: an over-long `title`, `name`, `phone` or `email` is 400 and a request body over 64 KB is 413, both with the usual `message` body.

**Client:** Fine.

**38.** Binding: the server listens only on 127.0.0.1 and sends no CORS headers. It refuses to start with a clear message on stderr when IMPORT_FILE is given and DATA_DIR already holds data.

**Client:** Fine.
