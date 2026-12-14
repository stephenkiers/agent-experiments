# What reviewers said should change, and what the client said

**1.** When an organiser lowers the number of places, the service pushes the latest sign-ups back onto the waiting list. People we've already told they're going should keep their place: the trip should show as over-full and nobody should move up until the numbers fall below the new limit (or the organiser should have to choose who comes off).

**Client:** Fine.

**2.** Emails give trip times in UTC, so in summer time members could turn up an hour out. Every email, including reminders and change notices, should show the club's own local time, with clock changes handled.

**Client:** Fine.

**3.** A trip is only a title, a time and a number of places, so no email tells members where to meet or what to expect. Organisers should be able to add a meeting place and details (distance, difficulty, what to bring), and these should show on the trip and in the sign-up, promotion, reminder and change emails.

**Client:** Fine.

**4.** When a member rings or emails an organiser to join or drop out, or someone needs taking off a walk, the organiser can do nothing short of removing them from the club. Organisers should be able to add a member to a trip and take one off, with the member emailed and the waiting list updated.

**Client:** Fine.

**5.** When a member's name, phone or email is wrong or changes, or someone becomes or stops being an organiser, the only way is to delete and re-add them, which loses their trip places. Organisers should be able to edit a member, and members should be able to update their own name and phone.

**Client:** Fine.

**6.** When someone drops out shortly before a walk, organisers hear nothing, even though they may be expecting that person or need to chase whoever moved up. Organisers should get an email about late drop-outs (say, within 48 hours of the start), saying who left and who took the place.

**Client:** Fine.

**7.** Someone on the waiting list can be moved to going minutes before the start, when they've probably made other plans and may not see the email. Automatic promotion should stop at a cut-off (say, the evening before), after which organisers are told a place is free and can offer it themselves.

**Client:** Not quite. In the last 24 hours a freed place isn't given out automatically, but it isn't left for the organisers either. Everyone waiting is emailed, and the first to accept with `POST /trips/{id}/accept` gets it. The window is `late_window_hours` in the config.

**8.** People still on the waiting list when the reminders go out hear nothing and may turn up anyway. They should get an email before the trip saying they don't have a place yet and whether one could still come up.

**Client:** No. The reminder goes only to people with a place, two days before. People waiting don't get one.

**9.** When a new member is added, the welcome email only says to log in with their address and gives no link or way to do it. It should tell them exactly how to get started, with a link to the site where they can ask for a login link.

**Client:** Fine.

**10.** The trip list returns every trip ever created, past and cancelled ones mixed in with what's coming up. By default members should see only upcoming trips (with cancellations clearly marked), and organisers should be able to look up past ones.

**Client:** Fine.

**11.** Someone who gets a place less than a day before the walk is sent the sign-up or promotion email and then a reminder straight after. They should get just one email that covers both.

**Client:** No. If someone gets a place after the reminder time has passed, they're sent the reminder straight away, once, as well as the usual email.

**12.** When someone loses their phone, uses a shared computer or fears someone else is logged in as them, neither they nor an organiser can end that login, because signing out only ends the session in hand and the only other remedy is deleting the member. I want a member to be able to sign out everywhere, and an organiser to be able to do it for them.

**Client:** Fine.

**13.** When an organiser steps down, the only way to take away their access to everyone's phone numbers and email addresses is to remove them from the club, which also drops them from their trips. I want to be able to turn organiser rights off (and on) for an existing member.

**Client:** Fine.

**14.** When a member's email address is mistyped or changes, nobody can correct it, so login links and trip emails can keep going to a stranger who can log in as that member. I want an organiser to be able to change the address, which should cancel the old login links and sessions.

**Client:** Fine.

**15.** Anyone who knows a member's email address can request ten login links, which floods their inbox and then silently stops the member getting a new link until the old ones expire. I want requests spaced out sensibly, so a stranger can't bombard a member or keep them from logging in.

**Client:** At most 3 login links per address per hour, and that counts addresses that aren't members too. A fourth request sends no mail, and the reply looks the same.

**16.** A login stays valid for six months after its last use and never ends if it keeps being used, so an old or borrowed device can keep access indefinitely, including an organiser's access to everyone's details. I want logins to run out sooner, especially for organisers.

**Client:** Staying logged in lasts 90 days, the same for everyone. Nothing here is worth stealing, and members shouldn't keep having to log in.

**17.** When a member asks for several login links and uses one, the others still work until they expire. I want logging in to cancel that member's other unused links.

**Client:** No. Each link works for 7 days and can be used more than once. Members open mail days late and click whichever email they find first.

**18.** When organisers remove members, cancel or change trips, or add another organiser, nothing records who did it, so a mistake or a misused organiser login can't be traced. I want a simple record of organiser actions showing who did what and when.

**Client:** Fine.

**19.** When I or another organiser get an email time for a walk, it says UTC, so in summer time members could turn up an hour out. Emails should show our local clock time.

**Client:** Fine.

**20.** When a member phones or texts to say they can't come, or asks to be put down, organisers can't do anything because only the member can sign up or drop out. Organisers should be able to add or remove someone on a trip.

**Client:** Fine.

**21.** When a member's email, name or phone changes or is mistyped, or I want to make someone an organiser, the only way is to delete and re-add them, which loses their trips and waiting-list places. Organisers should be able to edit a member.

**Client:** Fine.

**22.** When someone drops out shortly before a walk, organisers aren't told, so the leader may wait for them or not know who has taken the place. Organisers should get an email about late drop-outs and any resulting promotion.

**Client:** Fine.

**23.** When a place comes free minutes before a walk starts, the first person waiting is automatically made 'going' even though they probably can't get there. Close to the start, the service should stop auto-promoting, or ask them to confirm, and let the organiser decide.

**Client:** In the last 24 hours, nobody is moved up automatically, and the organiser doesn't pick either. Everyone waiting is emailed, and the first to accept with `POST /trips/{id}/accept` gets the place. The hours are `late_window_hours`.

**24.** When I remove someone who has left the club, they also vanish from the lists of walks already held. Past trips should keep a record of who was on them, and only future places should be freed.

**Client:** Fine.

**25.** When someone signs up or is promoted less than a day before a walk, they get the confirmation and then a reminder within moments. They should get just one email.

**Client:** No. If they get the place after the reminder time, they're sent the reminder at once, one time, as well as the usual email.

**26.** If the first organiser's address is typed wrongly at first start, correcting ORGANISER_EMAIL and restarting does nothing, leaving nobody able to log in. The service should make the configured address an organiser on restart.

**Client:** Fine.

**27.** When a walk is about to start and someone is still on the waiting list, they hear nothing and may wonder whether to turn up. The day before, they should be told they don't yet have a place.

**Client:** No. The reminder goes only to people with a place. People waiting don't get one.

**28.** When members look at the trip list, every past and cancelled walk since the beginning is included, oldest first. It should show upcoming walks by default, with past ones available separately.

**Client:** Fine.

**29.** If the computer or its disk fails, the single database holding all members and sign-ups is lost, with no copy. The service should take regular backups and explain how to restore one.

**Client:** Fine.

**30.** When a member changes their email address or phone number, or their name was typed wrongly, nobody can edit it, and the only way is to remove them and add them again, which loses all their places and waiting-list spots. Organisers, and ideally members for their own details, should be able to correct it in place.

**Client:** Fine.

**31.** When another volunteer takes on organising, or an organiser steps down, the service can only set this as a member is added. An organiser should be able to switch it on or off for an existing member without removing them and losing their sign-ups.

**Client:** Fine.

**32.** When organisers need to tell people where to meet, what to bring, how hard the walk is or what it costs, a trip can only hold a title, start time and number of places. Trips should also have a meeting place and a free-text description that organisers can edit and that appear in the emails, with members told when the meeting place changes.

**Client:** Fine.

**33.** When an email or screen shows a trip time, emails give it in UTC, so in summer time or another time zone members could turn up at the wrong hour. Emails should show the club's local time, with the time zone set in one place.

**Client:** Fine.

**34.** When the screens are built or moved to their real web address, the login email still points to the fixed placeholder https://club.example/login. The address should be a setting we can change without editing the program, keeping the current one as the default.

**Client:** Fine.

**35.** When we add something new later, such as a meeting place or a second reminder, the saved database is only created if missing and never updated, so an existing installation would not gain the new fields. The service should upgrade its stored data on start without losing members or sign-ups.

**Client:** Fine.

**36.** When the club wants the reminder earlier (say two days before, so there is time to fill a dropped place) or wants two reminders, it is fixed at 24 hours and only one can be recorded per person. The reminder time should be a setting, and the service should be able to keep track of more than one reminder.

**Client:** There's one reminder, not two. Its timing comes from the config: `reminder_days` (2) and `reminder_hour` (9).

**37.** When a member leaves the club and is removed, every record that they were on past trips is deleted along with them. They should be marked as former members who cannot log in and are taken off future trips, with past attendance kept.

**Client:** Fine.

**38.** When months of trips have built up, the trip list returns every past and cancelled trip mixed in with the coming ones. It should show upcoming trips by default, with past ones available separately.

**Client:** Fine.

**39.** When a trip or reminder email gives the time, it shows it in UTC, so in summer time (or anywhere off UTC) members could turn up at the wrong time. It should show the club's local time.

**Client:** Fine.

**40.** When someone drops out shortly before a trip, even minutes before, the service moves the next waiting person to 'going' and they may never see it in time. Near the start it should stop moving people up automatically, or ask them to confirm, and let the organiser know.

**Client:** In the last 24 hours, nobody is moved up automatically. Instead, everyone waiting is emailed, and the first to accept with `POST /trips/{id}/accept` gets the place. The hours are `late_window_hours`.

**41.** When a member can't log in or use the app and phones an organiser to join or drop out, the organiser has no way to do it for them. Organisers should be able to add someone to a trip or take them off, with the usual emails.

**Client:** Fine.

**42.** When a member drops out, especially just before a trip, or a place passes to someone on the waiting list, organisers hear nothing and only find out if they check. They should be emailed, at least for late changes.

**Client:** Fine.

**43.** When a member's email, phone or name is wrong or changes, or someone needs to become or stop being an organiser, the only fix is to remove and re-add them, which loses their trip places and waiting-list spot. Organisers should be able to edit members, and members their own phone and name.

**Client:** Fine.

**44.** When an organiser sets up a trip, they can only give a title, start time and number of places, so members aren't told where to meet, how hard or long the walk is, or what to bring. Trips should have a description and meeting point, shown in the app and in emails, and people signed up should be told if these change.

**Client:** Fine.

**45.** When two members, such as a couple, share one email address, the second is refused as already a member. The club should be able to register both and let each sign up for trips separately.

**Client:** No. Every member has their own address, and a second member with the same one is refused. Addresses are compared ignoring case and spaces.

**46.** When members get a welcome, sign-up, promotion or reminder email, it gives no link to log in or drop out, even though some ask them to drop out. These emails should include the site address and say simply how to do it.

**Client:** Fine.

**47.** When members look at the list of trips, they get every past and cancelled trip as well, oldest first, so the list gets longer and next week's walk gets buried. It should show upcoming trips by default and keep past ones separate.

**Client:** Fine.

**48.** When an organiser cancels or changes a trip, the email can't say why or what to do instead, and there is no other way to message the people signed up. Organisers should be able to add a note, such as 'cancelled because of the weather'.

**Client:** Fine.

**49.** When someone signs up or is moved up less than a day before a trip, they get a confirmation and then a 'reminder' within moments. They should get just one email with everything they need.

**Client:** No. If they get the place after the reminder time, the reminder is sent to them at once, one time, as well as the usual email.
