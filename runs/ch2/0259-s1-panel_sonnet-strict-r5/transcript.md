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
