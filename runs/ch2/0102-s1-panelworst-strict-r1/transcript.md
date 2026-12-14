# Questions put to the client, and the client's answers

**Q1.** When a place frees up (a dropout, a removed member or an increase in places) and people are waiting, should the first in line be moved to going automatically and emailed, or be offered the place and have to accept it (and if so, how long do they have)?

**A.** Moved up automatically and emailed. It's fair and it's no work for the organiser. The exception is the last 24 hours before a trip: then nobody is moved, everyone waiting is emailed, and the first to accept with `POST /trips/{id}/accept` gets it.

**Q2.** If an organiser reduces places below the number already going, should the change be refused, should everyone keep their place, or should the latest sign-ups move to the front of the waiting list?

**A.** Everyone keeps their place. The tool doesn't throw anyone off a trip by itself. The trip is just over-full, takes no more sign-ups, and nobody moves up until it's back below the new number. The organiser sorts it out.

**Q3.** Is there a cut-off before a trip (and if so, how long before) after which members can no longer sign up or drop out, or waiting people are no longer moved up?

**A.** There's no cut-off for signing up or dropping out before the trip starts. Inside the last 24 hours, a freed place isn't given out automatically. Everyone waiting is emailed and the first to accept gets it, because someone moved up an hour before might never see the email. The hours are `late_window_hours` in the config.

**Q4.** Which changes to a trip (title, date, number of places, cancellation) should email people, and should those on the waiting list get these emails too?

**A.** A cancellation emails everyone signed up or waiting, and the trip stays in the list with `"cancelled": true`. A trip that just vanishes makes people phone. For the other changes, I haven't thought about that. Your call.

**Q5.** Which other events should email a member: only things others cause (such as being moved up, or their account being added or removed), or also confirmations of their own signing up, joining the waiting list and dropping out?

**A.** Anything an organiser does for them, like signing them up or dropping them out, gets them an email. Ask me about specifics.

**Q6.** How long before a trip should the reminder go out, and should it go only to people with a place or also to those waiting?

**A.** One reminder, 2 days before at 09:00 club time, only to people with a place. It should say how to drop out. Two days leaves time to fill a freed place before the 24-hour rule starts. The numbers are `reminder_days` and `reminder_hour` in the config.

**Q7.** Should ordinary members see who else is going or waiting, or only the counts and their own status and waiting position?

**A.** A member with a place sees the others going as first name and initial, like `{"name": "Mary O."}`. A member without a place sees only how many are going. Nobody but organisers sees the waiting list or its length. A member sees their own state and position under `me`.

**Q8.** Can organisers sign a member up or drop them from a trip on their behalf, for example for someone who phones in or has no easy email access?

**A.** Yes. Some members phone. The organiser passes `member_id` in the sign-up or drop-out body, and the member is emailed.

**Q9.** Can organisers sign up for and drop out of trips like any other member, taking up places?

**A.** I haven't thought about that. Your call.

**Q10.** When a member is removed, should they be taken off all upcoming trips (with waiting people moved up and emailed), and should their login sessions and links stop working immediately?

**A.** Yes. They're switched off and can't log in. Their places on future trips are freed and passed on by the normal rules, with mail to whoever moves up.

**Q11.** When a member is removed, must their name, phone and email be erased, or can they be kept, including in the permanent attendance records of past trips?

**A.** Keep them. A removed member is switched off, not deleted, and past trips still show them. The club wants its trip history.

**Q12.** Is each person identified by their email address, so that adding an existing one (ignoring capitals and stray spaces) is refused, or can two members, such as a couple, share one?

**A.** Every member has their own address, so a couple can't share one. Addresses are compared ignoring capitals and spaces, and a second member with the same address is refused.

**Q13.** How long should an emailed login link stay valid, should it work only once, how long should someone stay logged in, and do you need a log out action?

**A.** The link works for 7 days and can be used more than once. Staying logged in lasts 90 days. Members open mail days late and click twice, and nothing here is worth stealing. Log out I haven't thought about. Your call.

**Q14.** Once a trip has started, should sign-ups, dropouts, edits and cancellation all be refused?

**A.** Sign-ups are refused once it's started, and so are drop-outs. A drop-out gets a plain message saying the trip has started, and they still show as going. Edits and cancellation I haven't thought about. Your call.

**Q15.** Should cancelled and past trips still appear in the trip list and trip pages, marked as such, and can a cancelled trip ever be reinstated?

**A.** Cancelled trips stay in the list marked `"cancelled": true`. Past trips are left out unless asked for. Reinstating I haven't thought about. Your call.

**Q16.** In which local time zone do members and organisers think of trip times, so that emails and reminders show that time rather than UTC?

**A.** The club's own zone, set once as `timezone` in `DATA_DIR/config.json`, and `Europe/London` if it isn't set. Everyone's in one place, so 9:00 must mean 9:00.

**Q17.** If someone gets a place after the reminder time has already passed (late sign-up or promotion), should they get a reminder straight away or none?

**A.** Straight away, once.

**Q18.** If an organiser moves a trip's date or time after reminders have gone out, should a new reminder be sent for the new time?

**A.** I haven't thought about that. Your call.

**Q19.** Who can edit a member's name, phone or email (the member, organisers or both), can organiser status be changed after adding them, and should an email change keep the same record and history?

**A.** I haven't thought about that. Your call.

**Q20.** Who can remove an organiser or take away that role, and should removing yourself or the last remaining organiser be refused?

**A.** I haven't thought about that. Your call.

**Q21.** Can a removed member be added again with the same email, and if so, do they get their old record and history back or start as new?

**A.** I haven't thought about that. Your call.

**Q22.** If someone drops out and then signs up again, do they go to the back of the queue?

**A.** Yes, they go to the back.

**Q23.** Is there a limit on how many trips a member can be signed up or waiting for, including trips on the same day or at overlapping times?

**A.** I haven't thought about that. Your call.

**Q24.** Do you have existing members or trips to bring in (such as the list of 200 members), in what format, and does it contain duplicates or shared email addresses?

**A.** I haven't thought about that. Your call.

**Q25.** Should trips have any other details that screens or emails would need, such as a meeting point, description or cost?

**A.** I haven't thought about that. Your call.

**Q26.** Are name and phone number required for every member, and must phone numbers be checked or stored in a particular format?

**A.** I haven't thought about that. Your call.

**Q27.** Should a login request for an unknown or removed email get the same reply as for a member (200, no email sent), so nobody can find out who belongs to the club?

**A.** Yes, the same status and the same body either way. Otherwise anyone can find out who's in the club.

**Q28.** Is Python's built-in web server really meant to face the public internet? Its docs warn against that, so will something like an HTTPS proxy sit in front of it, and who will set that up?

**A.** That's up to you.

**Q29.** Who or what will turn the JSON files in the outbox into real emails, and do they expect anything beyond `to`, `subject`, `body` and `kind`, such as deleting or marking files once sent?

**A.** The club will move to a mail service later, so the sending needs to be swappable by a setting. `MAIL_SENDER` names a Python module with `send(message)`, and it gets the same dict that would have gone to the outbox. Writing to the outbox is the default.

**Q30.** Will the screens be a website served from a different address that calls this service directly from the browser (requiring cross-origin requests), and who is building it?

**A.** I haven't thought about that. Your call.

**Q31.** Which machine and operating system will this run on for real (Linux server, Windows PC, Mac, Raspberry Pi)?

**A.** I haven't thought about that. Your call.

**Q32.** Which Python 3 version is installed there, or what is the oldest one that must be supported?

**A.** I haven't thought about that. Your call.

**Q33.** Will the server run continuously under something that restarts it after a crash or reboot, or will a volunteer start it by hand?

**A.** I haven't thought about that. Your call.

**Q34.** If the server is off or restarting when a reminder is due, should it send it late when it comes back (as long as the trip hasn't started), or skip it?

**A.** Each reminder goes out exactly once, so it's sent when the server comes back, not skipped and not doubled.

**Q35.** Once it is live, can someone back up the data folder, and is there anything you must be able to read or recover by hand without the program?

**A.** The club must be able to leave. An organiser can take everything out as one JSON file with `GET /export`, and a new server started with `IMPORT_FILE` and an empty `DATA_DIR` picks it up as it was.

**Q36.** Do you need a history of who signed up, dropped out or was moved up, and when, to settle disputes about places?

**A.** I haven't thought about that. Your call.

**Q37.** Should organisers be emailed about anything, such as dropouts or a trip filling up?

**A.** I haven't thought about that. Your call.

**Q38.** Should `places_taken` count exactly the people in `going`, with no places held for anyone on the waiting list who hasn't yet accepted?

**A.** Yes, `places_taken` counts the places of the people going. A booking with a guest counts as 2.

**Q39.** Can an organiser create a trip, or move one, to a date in the past?

**A.** I haven't thought about that. Your call.

**Q40.** Can two trips share the same title and start time, or should that be refused as an accidental duplicate?

**A.** I haven't thought about that. Your call.

**Q41.** A booking with a guest counts as 2, but nothing else mentions guests. Can members bring one, and is it limited to one per member per trip? What must be recorded about the guest (name, phone or nothing), and who can see it in the going and waiting lists? How should a member or organiser ask for one: is there a request body your screen builder or tests already expect (e.g. `{"guest": true}` or `{"guest_name": "..."}` instead of `{}`)?

**A.** Yes, one guest per member per trip. Partners come along, and more than one would crowd members out. The guest is named and takes a place: the sign-up body carries `guest_name`, and in an organiser's `going` and `waiting` lists the entry has `guest_name` too.

**Q42.** If a booking of 2 is first in the waiting list and only 1 place is free, should they keep waiting while the next single person moves up, should everyone behind them wait too, or should they be offered the single place without the guest? Does the same apply to accepting a place in the last 24 hours?

**A.** The pair keeps their spot at the front, and the single person behind them gets the one place. An empty seat is worse than a skipped turn. In the last 24 hours it's the usual rule: everyone waiting is emailed and the first to accept gets it. How a pair accepting a single place works then, I haven't thought about. Your call.

**Q43.** Can someone already going or waiting add or remove a guest without losing their own place or queue position? If adding a guest doesn't fit, what happens to the member's own place?

**A.** Adding a guest later is a second `POST /trips/{id}/signup` with `guest_name`. If the trip is full it's refused with a plain message and their booking stays as it was, because a guest never waits alone. Removing a guest, or adding one while waiting, I haven't thought about. Your call.

**Q44.** In the last 24 hours, if a place is free while people are waiting, can someone not on the waiting list take it by signing up, or must they join the list so that those already waiting can accept it?

**A.** I haven't thought about that. Your call.

**Q45.** Can an organiser put a member straight into a full trip, over the limit or ahead of the waiting list, or does that member join the waiting list like anyone else?

**A.** They join the waiting list like anyone else. A full trip is full.

**Q46.** Besides signing someone up or dropping them out, which organiser actions should email the member: adding them (a welcome email), removing them, or editing their details?

**A.** A removed member gets no email. A welcome email and edits to their details I haven't thought about. Your call.

**Q47.** If the mail service fails, should the sign-up or change still succeed and the email be retried until it goes, including after a restart, or is logging the failure enough? Will your `send(message)` module raise an exception on failure? If a crash leaves it unclear whether an email went out, would you rather risk sending it twice or not at all?

**A.** The sign-up still succeeds, because it mustn't be lost just because the mail service is down. The failed mail is kept, and organisers can list failures with `GET /mail/failures`. Yes, the module raises when it fails. Retrying, and twice versus not at all, I haven't thought about. Your call.

**Q48.** When a trip's title or start time changes, may I email everyone going and waiting about date changes only, or does the website builder or members already rely on being told about these other changes in some way?

**A.** Nobody relies on anything there. I haven't thought about those emails, so it's your call.

**Q49.** There are no screens yet, so what should the reminder email tell people about how to drop out (for example a web address, or an organiser to phone or email)?

**A.** I haven't thought about that. Your call.

**Q50.** Organisers can sign up and drop out a member who phones in. Can they also use `member_id` to accept a freed place for that member through `/accept`?

**A.** I haven't thought about that. Your call.

**Q51.** Do your screen builder or tests expect exact API shapes, or can I define them? This covers the field names and state values under `me` (including guests), and how to ask for past trips (e.g. `GET /trips?past=true`).

**A.** Under `me` the screens expect `status` as one of `going`, `waiting`, `offered` or `none`, with `position` when waiting. A member with a place also gets `going` as a list like `{"name": "Mary O."}`. Guests under `me` and how to ask for past trips I haven't thought about. Your call.

**Q52.** Do the screens need a way to list members, including switched-off ones, so that organisers can find the `member_id` to remove or sign up someone?

**A.** I haven't thought about that. Your call.

**Q53.** After a trip has started, do organisers need to correct who actually went (no-shows or people who just turned up), or is the going list at the start time the permanent history?

**A.** I haven't thought about that. Your call.

**Q54.** After moving to a new server with the export file, should people stay logged in, and should already-emailed login links keep working?

**A.** I haven't thought about that. Your call.

**Q55.** Should `config.json` hold any settings besides `timezone`, `late_window_hours`, `reminder_days` and `reminder_hour`, such as the club's name or the web address used in email links?

**A.** Yes. It also holds `club_name`, `guest_limit` (1), `empty_place_alert_hours` (6), `claim_hours` (24) and `club_contact`, an address. The numbers will be argued about at the next committee meeting. A web address for links I haven't thought about. Your call.
