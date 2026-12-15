# Questions put to the client, and the client's answers

**Q1.** When a place frees up (someone drops out or is removed) or an organiser increases the number of places, should the next people on the waiting list be moved to 'going' automatically in list order and emailed, or be offered the place and have to confirm it (and if so, by what deadline)?

**A.** Automatically. The first person waiting gets the place and is emailed. It's fair, and it's no work for the organiser. The same goes when an organiser raises the number of places: people waiting move up by the normal rules, with mail.

**Q2.** With no mail server and only the standard library, who turns the outbox JSON files into real emails, and does that sender delete or move files after sending them?

**A.** How mail is sent has to be swappable by a setting. `MAIL_SENDER` names a Python module with `send(message)`, and by default it just writes to the outbox. We'll move to a mail service later. What happens to the files after sending I haven't thought about. Your call.

**Q3.** Until when can members sign up or drop out: up to the start time, some period before it, or with no limit? Should automatic promotion from the waiting list stop at the same point or at its own cut-off?

**A.** Up to the start time: nobody signs up, or drops out, once a trip has started. Automatic moving up stops earlier, 24 hours before the start, set by `late_window_hours`. After that, everyone waiting is emailed and the first to accept gets the place, because someone moved up an hour before may never see it.

**Q4.** If an organiser lowers the number of places below the number already going, should we refuse the change, move the latest sign-ups to the front of the waiting list and tell them, or let everyone keep their place?

**A.** Let everyone keep their place. The trip is over-full, takes no more sign-ups, and the organiser sorts it out. The tool doesn't throw anyone off a trip by itself.

**Q5.** Which changes should email people: signing up, joining the waiting list, dropping out, promotion, being moved to the waiting list, changes to a trip's title, time or number of places, cancellation, removal from a trip, or removal from the club?

**A.** The one that matters most is that whoever gets a freed place from the waiting list is emailed. Ask me about specifics.

**Q6.** Should people get a confirmation email for their own actions (such as signing up, joining the waiting list or dropping out), or only be emailed about changes made by others?

**A.** I haven't thought about that. Your call.

**Q7.** When a trip changes or is cancelled, should the people on the waiting list be emailed as well as those going?

**A.** For a cancellation, yes: everyone signed up or waiting is emailed. Other changes to a trip I haven't thought about. Your call.

**Q8.** How long before a trip should the reminder go out (for example 24 or 48 hours), and should it go only to people with a place, or also to those waiting and the organisers?

**A.** Two days before, at 09:00 club time, only to people with a place, and it says how to drop out. Two days gives time to fill a freed place before the 24-hour rule starts. Put them in the config as `reminder_days` and `reminder_hour`.

**Q9.** If someone gets a place, or a trip is created or moved, after the reminder time has passed but before the trip starts, should a reminder be sent straight away or not at all?

**A.** Someone who gets a place after the reminder time gets the reminder straight away, once. The other cases I haven't thought about. Your call.

**Q10.** If a trip's start time changes after reminders have gone out, should a new reminder be sent for the new time?

**A.** I haven't thought about that. Your call.

**Q11.** Can organisers sign up for trips themselves and take up places like any other member?

**A.** I haven't thought about that. Your call.

**Q12.** Do organisers need to add or remove other people on a specific trip on their behalf (for example, a member who phones in)?

**A.** Yes. Some members phone, so an organiser can sign a member up or drop them out on their behalf, and the member is emailed. The organiser's call carries `member_id`, and `guest_name` if wanted.

**Q13.** Should ordinary members see who else is going on a trip, or only the numbers? Should they see their own status, including their position on the waiting list?

**A.** Phone numbers mustn't get around. A member with a place sees the others going as first name and initial, like `{"name": "Mary O."}` in the `going` list. A member without a place sees only how many are going. And yes, they see their own state in `me` (going, waiting with their `position`, offered, or none), but not how long the waiting list is or who's on it.

**Q14.** When a member is removed from the club, should they be taken off all upcoming trips and waiting lists (with waiting people promoted) and logged out immediately?

**A.** Yes. They're switched off, not deleted, so they can't log in, and their places on future trips are freed and passed on as usual. Past trips still show them, because the club wants its history. The removed member gets no mail.

**Q15.** How long should an emailed login link stay valid, and should it work only once?

**A.** Seven days, and it can be used more than once. Members open mail days late and click twice, and nothing here is worth stealing.

**Q16.** How long should someone stay logged in before needing a new link, and do you need a way to log out?

**A.** Ninety days. Whether they need a way to log out I haven't thought about. Your call.

**Q17.** If someone asks for a login link with an email that isn't a member's, is it right to reply exactly as usual and send nothing, so outsiders can't discover who is in the club?

**A.** Yes, the same reply either way. Otherwise anyone can find out who's in the club.

**Q18.** Is one member record per email address, ignoring case and surrounding spaces, correct, or do some members (such as couples or families) share an address?

**A.** Every member has their own address. Compare addresses ignoring case and spaces, and refuse a second member with the same one.

**Q19.** Do you need to edit a member's name, phone or email, or make someone an organiser (or take that role away) after they are added, and if so who does it? Or is adding and removing enough for now?

**A.** I haven't thought about that. Your call.

**Q20.** Should removing the first organiser (the one set by ORGANISER_EMAIL) or the last remaining organiser be refused?

**A.** I haven't thought about that. Your call.

**Q21.** If a member drops out and signs up again, should that be allowed, with them joining the back of the queue if the trip is full?

**A.** Yes, and they go to the back of the queue.

**Q22.** Should the trip list include cancelled and past trips (marked as such), or show members only upcoming ones?

**A.** A cancelled trip stays in the list marked `"cancelled": true`, because a trip that vanishes makes people phone. Past trips are left out unless someone asks for them, and trips are listed soonest first.

**Q23.** Can a cancelled trip be reinstated or edited, or is cancellation final? Once a trip has started or been cancelled, should organisers' edits and cancellations be refused?

**A.** I haven't thought about that. Your call.

**Q24.** If the server was down or restarting, or the clock jumped past a reminder time, should the missed reminder be sent late, provided the trip hasn't started?

**A.** Each reminder is sent exactly once, whatever the restarts or clock jumps. Never twice, never lost.

**Q25.** Which time zone should dates and times in emails be shown in?

**A.** The club's own time zone, set once in the config as `timezone`, and written as 24-hour `HH:MM`. Everyone is in one place, and 9:00 must mean 9:00.

**Q26.** Do you have an existing member list to import, and if so, does it have duplicates or missing emails or phone numbers that we need to handle?

**A.** I haven't thought about that. Your call.

**Q27.** Are name and phone number required for every member, and should two members with the same name or phone number be allowed?

**A.** I haven't thought about that. Your call.

**Q28.** Should a removed member's name and history be kept on past trips, or must personal details be erased? Roughly how long must trip and attendance history, including names and phone numbers, be kept before it can or must be deleted?

**A.** Kept: past trips still show them, because the club wants its trip history. How long to keep it I haven't thought about. Your call.

**Q29.** If a removed person is added again with the same email, should that be allowed, and should they get their old record and history back or start as a new member?

**A.** I haven't thought about that. Your call.

**Q30.** Can a member sign up for trips that happen at the same time or on the same day, and is there any limit on how many trips one person can book?

**A.** I haven't thought about that. Your call.

**Q31.** Which machine and operating system will run this in production, and which exact Python 3 version is on it?

**A.** That's up to you.

**Q32.** Since the service only listens on 127.0.0.1, will it sit behind something that provides HTTPS, such as a reverse proxy?

**A.** That's up to you.

**Q33.** Will the screens built later be served from a different web address and call this service directly from the browser, so that it needs CORS headers?

**A.** That's up to you.

**Q34.** Should a refused action (signing up twice, signing up for a cancelled or started trip, dropping out when not on it) return an error, or succeed quietly with the current status? Should all these cases behave the same way?

**A.** Signing up twice, or dropping out when not on the trip, succeeds and returns the current state with a 200. They click twice, and an error makes them phone. Signing up for a trip that has started is refused, with a `message` in a plain sentence.

**Q35.** Should organisers be emailed about anything, such as a late dropout or a trip filling up?

**A.** I haven't thought about that. Your call.

**Q36.** Do you need a record of who did what and when (sign-ups, dropouts, organiser changes) to settle disputes about places?

**A.** Yes, for things an organiser does for someone else or to a trip: who, what and when, readable by organisers at `GET /log`. When a member says "I never dropped out", someone has to be able to check.

**Q37.** Can organisers create or move a trip to a time in the past, for example to record one that has already happened?

**A.** I haven't thought about that. Your call.

**Q38.** When a member gives a `guest_name` (today mentioned only for organisers), is the guest an extra person who takes their own place (counting in `places_taken` and possibly having to wait), or someone going instead of the member under the member's booking? And can members bring guests themselves when signing up, or only organisers on their behalf?

**A.** The guest is an extra person who comes along and takes a place of their own, so a booking with a guest counts 2 in `places_taken`. A member can bring one guest when they sign up themselves, by putting `guest_name` in the sign-up. Partners come along, but more than one guest would crowd members out.

**Q39.** Inside the late window, how does a member accept an offered place: by calling the ordinary `signup` again while logged in, through a new call such as `POST /trips/{id}/accept`, or by an email link that works on its own? Is accepting the only action needed, with no 'decline' and no expiry before the trip starts?

**A.** They call `POST /trips/{id}/accept` with `{}`, and it answers 200 `{"status": "going"}`. If nobody accepts, the offer stays open until the trip starts. A decline I haven't thought about. Your call.

**Q40.** While a freed place is on offer to the waiting list, is it held for those waiting, or can a member who isn't on the list sign up and take it? If it is held, until when (the trip's start)?

**A.** I haven't thought about that. Your call.

**Q41.** If guests take their own places, do member and guest wait and move up together or separately (for example when only one place is free)? If the member drops out, is dropped by an organiser or is removed from the club, does the guest go too, and can the guest be dropped on their own?

**A.** They wait and move up together. A member with a guest only moves up when two places are free, and someone behind them who needs one place goes ahead, because an empty seat is worse than a skipped turn. The guest goes when the member goes, for whatever reason, and never holds a place alone. Dropping just the guest I haven't thought about.

**Q42.** If two places are free in the late window, or someone joins the waiting list while an offer is open, can everyone waiting (including the newcomer) accept until all free places are gone? If someone accepts too late, do they keep their waiting-list position, and should the others be emailed that the place is taken?

**A.** Anyone who accepts too late is told plainly that the place has gone. As soon as the place is taken, everyone else who was offered it gets an email saying so. Two free places, newcomers, and whether they keep their position I haven't thought about. Your call.

**Q43.** Should `GET /log` also record members' own sign-ups, dropouts and accepted offers, and automatic moves off the waiting list, as well as organisers' actions, so that "I never dropped out" can be checked?

**A.** The log I need is for what organisers do for someone else or to a trip. Anything beyond that I haven't thought about. Your call.

**Q44.** What is the club's time zone (for example `Europe/London`)? Where should `timezone`, `late_window_hours`, `reminder_days` and `reminder_hour` be set (for example a JSON file or environment variables), and is editing one file and restarting, with the server refusing to start on a wrong value, acceptable for whoever changes them?

**A.** It goes in `DATA_DIR/config.json`, with `timezone` as an IANA name, and `Europe/London` if it isn't set. Editing that one file and restarting is fine. If the file is broken or the time zone is unknown, the server should refuse to start, print one plain line and exit non-zero, and never quietly fall back.

**Q45.** What should other members with a place see for a guest in the `going` list: the guest's name shortened like a member's, or something like "guest of Mary O."? Should the name show up anywhere else?

**A.** I haven't thought about what members see for a guest. Your call. For organisers, the entry in their `going` and `waiting` lists carries `guest_name`.

**Q46.** Can an organiser add someone to a trip that is already full (going over the limit on purpose), or do they join the waiting list like anyone else?

**A.** I haven't thought about that. Your call.

**Q47.** If an offer is open and the organiser moves the trip so it is more than 24 hours away again, should the free place go automatically to the first person waiting?

**A.** I haven't thought about that. Your call.

**Q48.** Can an organiser add or drop people after a trip has started (for example to correct who actually came), or is it locked for them too?

**A.** I haven't thought about that. Your call.

**Q49.** The reminder has to say how to drop out, but there are no screens yet: what should it tell people to do (a web address, contact an organiser, something else)?

**A.** I haven't thought about that. Your call.

**Q50.** With a real mail service, a failure or crash mid-send means "exactly once" can't be guaranteed. In that unclear case, is a rare duplicate email better than a lost one (the plan being to retry until the send succeeds)?

**A.** I haven't thought about that. Your call.

**Q51.** Will the organisers' screens need to list all members (with id, name, email and phone), for example to pick whom to sign up when someone phones?

**A.** I haven't thought about that. Your call.

**Q52.** Do you or the screen builder already expect particular names or shapes for things the contract leaves out, such as `me`, how to ask for past trips and the `GET /log` entries? If so, what are they?

**A.** Yes, for two of them. A member's `GET /trips/{id}` has `me`: `{"status": "going" | "waiting" | "offered" | "none"}`, with `position` when they're waiting. `GET /log` returns `{"log": [{"at", "by", "action", "member", "trip_id"}]}`, where `by` and `member` are email addresses. How to ask for past trips I haven't named. Your call.
