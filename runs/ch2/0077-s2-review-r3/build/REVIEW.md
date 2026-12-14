# What reviewers said should change, and what the client said

**1.** When a member rings or tells me they can't come, or can't use the website, I can't take them off a trip or put them on one, because only members can sign themselves up or drop out. Organisers should be able to add and remove a member on any trip, with the usual emails and waiting list moves.

**Client:** Fine.

**2.** When a member changes their phone number or email, has their name spelt wrong, or becomes an organiser, I can only remove them and add them again, which takes them off their trips, loses their waiting list spot and emails them that their membership has ended. Organisers should be able to edit a member in place, and members should be able to update their own name and phone.

**Client:** Fine.

**3.** When I cut the number of places on a trip, the last people to sign up lose places they were already told they had. The service should refuse to go below the number already going (and say how many that is) unless an organiser first takes specific people off.

**Client:** No, let the organiser cut the places and remove nobody. The trip is then over-full and takes no more sign-ups, and the organiser sorts it out. The tool doesn't throw anyone off a trip by itself.

**4.** When someone drops out shortly before a walk, the first person waiting is silently given the place and organisers hear nothing. Organisers should be emailed about late drop-outs, saying who left and who moved up, with a phone number, so they can check the newcomer has seen it.

**Client:** In the last 24 hours a freed place shouldn't be handed out automatically. Everyone waiting is emailed and the first to accept with `POST /trips/{id}/accept` gets it. Someone moved up an hour before may never see it, and the seat goes empty.

**5.** Emails give walk times in UTC, so whenever our local clocks differ from UTC (summer time, for example) members would turn up at the wrong time. Every time in an email should be in the club's local time.

**Client:** Fine.

**6.** A trip is only a title, a start time and a number of places, so members can't be told where to meet, how long or hard the walk is, or what to bring. Organisers should be able to add these details, and they should show on the trip and in the sign-up and reminder emails.

**Client:** Fine.

**7.** When I cancel or change a trip, the email can't say why or what to do instead, for example bad weather or a new meeting place. Organisers should be able to add a short message that goes out in that email.

**Client:** Fine.

**8.** Organisers have to remember to log in to find out who is coming on a walk. Around the time reminders go out, the organisers should be emailed the list of who is going, with phone numbers, and who is waiting.

**Client:** Fine.

**9.** The trip list shows every trip we have ever run, oldest first, with cancelled ones mixed in, so the next walk gets buried. It should show upcoming trips by default, with past ones available separately.

**Client:** Fine.

**10.** When I add a member they hear nothing and don't know they can now sign up. They should get a welcome email telling them how to log in.

**Client:** Fine.

**11.** The first organiser is created with the name "Organiser" and no phone number, and there is no way to correct it, so that is how I appear in emails and on trip lists. I should be able to set my real name and phone number.

**Client:** Fine.

**12.** When someone leaves the club or I remove them, the service only marks them as removed and keeps their name, email and phone for good, and organisers still see their name and phone on past trips. Their contact details should be erased, leaving at most a name or 'former member' in trip history.

**Client:** No, a removed member is switched off, not erased. They can't log in and their future places are freed, but past trips still show them. The club wants its trip history.

**13.** If I want someone to stop being an organiser, I can only remove them from the club, which also takes them off their upcoming trips. I should be able to take away just their organiser access, so they immediately lose sight of the member list and phone numbers but stay a member. I should also be able to make an existing member an organiser.

**Client:** Fine.

**14.** If I mistype a member's email, whoever owns that address can log in as them, and my only fix is to remove and re-add them, which loses their places and waiting list spots. An organiser should be able to correct the email (and name or phone) on the existing record, ending any logins and links tied to the old address.

**Client:** Fine.

**15.** If a member loses their phone or uses a shared computer, their login keeps working for up to 180 days, and logging out only ends the login they are using at that moment. A member or an organiser should be able to sign that member out everywhere without removing them from the club.

**Client:** Fine.

**16.** A login lasts six months however little it is used, which is long for an organiser who can see everyone's phone numbers and remove members. Organiser logins in particular should expire much sooner, or after a period of not being used.

**Client:** Staying logged in lasts 90 days, the same for everyone. Nothing here is worth stealing, and our organisers are members too.

**17.** Anyone who knows a member's address can make the service send them 5 login emails every hour, all day, without logging in. There should be a tighter limit, such as a short wait between links and a daily cap, that still lets the real member get in.

**Client:** The limit is 3 login links per address per hour, and requests for addresses that aren't members count too. That stops anyone filling an inbox without locking the real member out.

**18.** Any organiser can add another organiser or remove a member, including a fellow organiser, and nobody else is told and no record is kept of who did it. The service should record who made these changes and tell the other organisers when someone gains or loses organiser access.

**Client:** Fine.

**19.** If the first organiser's email is mistyped at first start, whoever owns that address holds full control, and correcting ORGANISER_EMAIL and restarting does nothing. There should be a clear way for whoever runs the service to fix or recover the organiser account.

**Client:** Fine.

**20.** When a member phones or texts an organiser to drop out or be added, or doesn't turn up to claim a place, the organiser has no way to change the trip list, because only the member can sign themselves up or drop out. Organisers should be able to add or remove a member on a trip, with the usual emails and waiting-list moves.

**Client:** Fine.

**21.** When a member's email, name or phone number is wrong or changes, the only fix is to remove and re-add them, which emails them that their membership has ended and loses their trip places and queue positions. Organisers should be able to edit a member's details, including the first organiser's placeholder name and blank phone number.

**Client:** Fine.

**22.** Our trips run on local time, but emails give start and reminder times in UTC, so during summer time members could turn up at the wrong hour. Emails should show the club's local time.

**Client:** Fine.

**23.** When someone drops out close to the start, even minutes before, the next person on the waiting list is silently given the place and the organiser hears nothing. Organisers should be told about late dropouts, and after a sensible cut-off the waiting person should be asked to confirm, or an organiser should decide, rather than being assumed to be coming.

**Client:** Asked to confirm, not an organiser deciding. In the last 24 hours (`late_window_hours`) everyone waiting is emailed and the first to accept with `POST /trips/{id}/accept` gets the place.

**24.** If a login email is slow or goes missing and a member asks again, after five tries the service says a link is on its way but sends nothing until an old one expires an hour later. A member should always be able to get a fresh working link after a short wait, for example by replacing the oldest one.

**Client:** Keep it at 3 links per address per hour. A link works for 7 days and can be used more than once, so an earlier one still gets them in.

**25.** All our members, trips and sign-ups sit in one database file with no backup, so a damaged disk or a bad mistake would lose everything. The service should take regular dated backups and come with simple instructions for restoring one without re-sending old emails.

**Client:** Fine.

**26.** If emails can't be written or reminders keep failing, the only sign is a line in the server log, and the health check still says all is well. The health check or an organiser view should show that emails are stuck or reminders aren't running, so someone finds out before members miss a trip.

**Client:** Fine.

**27.** When someone says they signed up, or asks who dropped out or changed a trip, there's nothing to check, because dropping out deletes the sign-up and organiser actions aren't recorded. The service should keep a history of sign-ups, dropouts, removals and trip changes, with who did it and when.

**Client:** Fine.

**28.** If the first organiser's email is mistyped, correcting ORGANISER_EMAIL and restarting does nothing because an organiser already exists, so nobody can log in. There should be a simple way to recover or correct organiser access without editing the database.

**Client:** Fine.

**29.** We have about 200 members to get in at the start, and they can only be added one call at a time, each needing exact formatting. There should be a way to import our member list in one go that reports which rows failed and why.

**Client:** Fine.

**30.** The trip list returns every trip we have ever run or cancelled, oldest first, so after a year members have to wade through old trips to find the next one. It should show upcoming trips by default, with past ones available separately.

**Client:** Fine.

**31.** When a member changes their phone number, email address or name, or an organiser typed it wrongly, there is no way to edit it, and removing and re-adding them takes them off their upcoming trips. Organisers should be able to correct a member's details, and members their own, with sign-ups kept.

**Client:** Fine.

**32.** When the committee changes, an existing member cannot be made an organiser or stop being one, and the first organiser is stuck with the name 'Organiser' and no phone number. An organiser should be able to change who is an organiser and fill in those details without removing anyone.

**Client:** Fine.

**33.** When an email gives a trip's time, it shows it in UTC, so during summer time members would read a time an hour off from when we actually meet. Emails should show our local time, with the time zone as a setting we can change.

**Client:** Fine.

**34.** When we set up a trip, we can only give a title, start time and number of places. We should also be able to record and later change details such as the meeting point, distance, difficulty, cost and what to bring, and members should see them on the trip and in its emails.

**Client:** Fine.

**35.** When someone gets a login link, it points to the made-up address https://club.example/login, fixed inside the service. We should be able to set it to the real address of the screens once they are built, and change it if they move.

**Client:** Fine.

**36.** When a trip needs more notice, for example to arrange lifts or buy tickets, the reminder still goes exactly one day before. Organisers should be able to choose how long before it goes, for the club and ideally for each trip.

**Client:** The reminder goes 2 days before at 09:00 club time, set for the club in `config.json` as `reminder_days` and `reminder_hour`. Two days gives time to fill a freed place before the 24-hour rule starts.

**37.** When someone rings an organiser to join or pull out, or cannot use email that day, the organiser can only watch the list and cannot change it. Organisers should be able to add a member to a trip or take them off, with the usual emails and waiting list moves.

**Client:** Fine.

**38.** When a member drops out, even just before the start, their sign-up is erased and someone from the waiting list is moved up automatically. We should keep a record of who dropped out and when, and be able to set a cut-off after which organisers handle changes, so that rules on late drop-outs can be added.

**Client:** Inside the last 24 hours (`late_window_hours`) organisers don't handle it. The freed place goes to whoever accepts first with `POST /trips/{id}/accept`, after everyone waiting is emailed.

**39.** When we want to change the club name in emails, their sign-off or their wording, for example to add an organiser's contact or a link to the trip, it is all fixed inside the service and signed 'The walking club'. We should be able to set our club's name and contact details and adjust the wording without rebuilding it.

**Client:** Fine.

**40.** When a later version needs to store something new, such as a meeting point or a member's emergency contact, the service only creates its data tables if they are missing and cannot upgrade existing ones. It should upgrade our saved members and trips safely, so new features do not mean losing or re-entering data.

**Client:** Fine.

**41.** When the club has run trips for a year or two, the trip list still returns every past and cancelled trip mixed in with the coming ones. It should show upcoming trips by default, with past and cancelled ones available separately.

**Client:** A cancelled trip stays in the list, marked with `"cancelled": true`. A trip that vanishes makes people phone.

**42.** When an organiser sets up a trip, they can only give a title, start time and number of places, so members don't know where to meet, how long or hard the walk is, or what to bring. Organisers should be able to add these and change them, and they should appear on the trip and in the emails, with members told if the meeting point changes.

**Client:** Fine.

**43.** When an email gives a trip's time, such as in a reminder, it shows UTC, so in summer a member could read it as an hour off and miss the walk. It should show the club's own local time, allowing for clock changes.

**Client:** Fine.

**44.** When a member phones or tells an organiser they can't come, or can't use the website, the organiser has no way to drop them out or sign them up. Organisers should be able to do both, with the member emailed and the waiting list moving up as usual.

**Client:** Fine.

**45.** When a member changes their phone number or email, or was entered wrongly, nobody can edit them. The only fix is to remove and re-add them, which loses their trip places and waiting list spots. Organisers should be able to edit a member, including making them an organiser or not, and members should be able to update their own name and phone. This includes the first organiser, who is stuck as "Organiser" with no phone number.

**Client:** Fine.

**46.** When someone drops out shortly before a trip, the first person waiting is given the place automatically, even minutes before the start when they are unlikely to see the email or get there. There should be a cut-off, or they should have to accept a late place, and the organiser should know whether they are really coming.

**Client:** Fine.

**47.** When someone drops out or is moved up from the waiting list at the last minute, organisers are not told, so they may wait for the wrong people or miss someone who is coming. Organisers should get an email about late changes to who is coming.

**Client:** Fine.

**48.** When an organiser cancels or changes a trip, they can't say why or add a note, so members get only a bare notice. They should be able to include a message, such as bad weather or a new car park, and to send a message to everyone signed up without having to change the trip.

**Client:** Fine.

**49.** When a trip is about to happen and someone is still on the waiting list, they hear nothing and may wonder whether to keep the day free or even turn up. They should get an email before the trip saying they don't have a place.

**Client:** Fine.

**50.** When a member or organiser looks at the list of trips, it shows every past and cancelled trip first, oldest at the top, so upcoming walks get buried as the months go by. It should show upcoming trips by default, with past ones available separately.

**Client:** Fine.

**51.** When an organiser adds a new member, that person is sent nothing, so they don't know they can now log in and sign up for trips. They should get a welcome email explaining how.

**Client:** Fine.

**52.** When an organiser looks at who is coming, they see names and phone numbers but no email addresses, and a phone number can be left blank. They should see both ways to reach each person, and a phone number should be asked for so nobody on a walk is uncontactable.

**Client:** Fine.
