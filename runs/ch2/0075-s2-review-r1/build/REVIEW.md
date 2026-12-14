# What reviewers said should change, and what the client said

**1.** When a member phones or texts an organiser to say they can't come, or someone without internet access wants a place, the organiser can only look at the list. Organisers should be able to sign a member up or take them off a trip, with the usual emails and waiting-list moves.

**Client:** Fine.

**2.** When a member drops out, especially in the last day or two before a trip, no organiser hears about it unless they go and check. The service should email the organisers (or the trip's leader) to say who dropped out and who, if anyone, got the place.

**Client:** Fine.

**3.** When a place comes free shortly before the start, even minutes before, the service gives it to the next person waiting and counts them as going. Inside a cut-off such as the evening before, it should not book them automatically. It should offer them the place to accept, or leave it to the organiser, so nobody is expected on a walk they never saw they were on.

**Client:** In the last 24 hours, a freed place isn't given to anyone automatically and isn't offered to just the next person. Everyone waiting is emailed, and the first to accept with `POST /trips/{id}/accept` gets it. The 24 hours is `late_window_hours` in the config.

**4.** Trips have only a title, a start time and a number of places, so booking and reminder emails don't say where to meet, how hard or long the walk is, what to bring or who is leading. Organisers should be able to record these, members should see them, and the emails should include them.

**Client:** Fine.

**5.** When a member changes their email or phone number, or someone needs to become or stop being an organiser, the only way is to remove them and add them again, which loses their places and their spot on waiting lists. Organisers should be able to edit a member's details, including the first organiser's placeholder name and blank phone.

**Client:** Fine.

**6.** Emails show trip times in UTC unless someone remembers to set a timezone, so in summer a UK club's members would be told to turn up an hour early. The service should use the club's local time by default, once we've confirmed where the club is.

**Client:** Fine.

**7.** The reminder goes only 24 hours before the start, which is too late for someone who can't come to free the place in time for a waiting member to plan for it. It should go about two or three days before.

**Client:** Two days before, at 09:00 club time, and only to people with a place. Two days gives time to fill a freed place before the 24-hour rule starts. Put it in the config as `reminder_days` and `reminder_hour`.

**8.** Someone who books, or comes off the waiting list, within a day of the trip gets the confirmation and then a separate reminder almost at once. They should get one email that does both jobs.

**Client:** Fine.

**9.** When an organiser cancels a trip or changes its time, the email can't say why or what happens next. The organiser should be able to add a short message, such as "cancelled because of the weather forecast", that goes out in that email.

**Client:** Fine.

**10.** When an organiser only corrects a typo in a trip's title, everyone signed up and waiting is emailed that the trip has changed. A title correction should send nothing, and emails should be kept for changes that affect people, such as the date or time.

**Client:** Fine.

**11.** The trip list shows every trip the club has ever run, oldest first, including cancelled ones, so the next walk gets buried as the months go by. It should show upcoming trips by default, with past ones available separately.

**Client:** Fine.

**12.** When someone stops being an organiser but stays in the club, there is no way to take away their organiser access, so they can still see phone numbers and change or cancel trips unless I remove them altogether. I want to be able to make a member an organiser, or stop them being one, without touching their membership or bookings.

**Client:** Fine.

**13.** When a member loses their phone or has used a shared computer, they stay logged in there for up to 90 days, and logging out only ends the session they are using. They, or an organiser, should be able to log them out everywhere without removing them from the club.

**Client:** Fine.

**14.** When a member's email address is wrong or someone else now has access to it, there is no way to change it, so whoever reads that inbox can keep logging in as them unless I remove the member and lose their bookings. Organisers should be able to correct a member's email and phone, and changing the email should end that member's existing sessions and login links.

**Client:** Fine.

**15.** When a member leaves and I remove them, their name, email and phone number are kept for good, with no way to erase them. I want to be able to delete a former member's contact details, while past trips can still show that someone came.

**Client:** A removed member is switched off, not deleted, and past trips still show them as they were. The club wants its trip history.

**16.** When an organiser opens an old or cancelled trip, they still see the phone numbers of people who have since been removed from the club. Former members' phone numbers should no longer be shown.

**Client:** Past trip lists stay as they were when a member is removed. They're switched off, not wiped out of the history.

**17.** When someone keeps typing a member's address into the login page, the service sends that member up to five emails every hour, indefinitely, and nothing limits one caller from doing this to many members. Repeated requests should be slowed much more, both for each address and for whoever is asking.

**Client:** At most 3 login links per email address per hour, and requests for addresses that aren't members count too. A fourth request sends nothing and gets the same reply.

**18.** When five unused links are already outstanding for a member, possibly requested by someone else, asking again sends nothing but still appears to succeed, so a member who can't find the earlier emails is stuck for up to an hour. A real member should still be able to get a fresh link after a short wait, for example by replacing the oldest one.

**Client:** No. It's at most 3 links per address per hour, and a fourth request sends nothing and gets the same reply. Since a link lasts 7 days and can be used again, any of the earlier emails will still get them in.

**19.** When a member logs in with one emailed link, any other links sent to them still work for the rest of the hour. Using one link should cancel the others.

**Client:** No. A link works for 7 days and can be used more than once. Members open mail days late and click twice.

**20.** When an organiser removes a member, adds another organiser, or changes or cancels a trip, nothing records who did it. I want a record of who did what and when, so that a mistake or misuse can be traced.

**Client:** Fine.

**21.** The saved data, including members' phone numbers and emails with working login links, is created with the computer's default file permissions, so other accounts on the same machine may be able to read it and log in as a member or organiser. Only the account running the service should be able to read it.

**Client:** Fine.

**22.** When a member changes their email address or phone number, or I mistype one, there is no way to edit it, and removing and re-adding them loses their trip places and waiting list spots. Organisers should be able to correct a member's details and keep their bookings.

**Client:** Fine.

**23.** When someone phones or texts an organiser to drop out, or can't get into their email, only the member can change their own booking. Organisers should be able to add or remove a person on a trip, with the usual emails and waiting list moves.

**Client:** Fine.

**24.** Trip times in our emails are shown in UTC unless whoever runs the service remembers to set CLUB_TIMEZONE, so in summer people could turn up at the wrong time. It should use our local time by default, or refuse to start until a timezone is set.

**Client:** Don't refuse to start. The club's zone is set once as `timezone` in `DATA_DIR/config.json`, and if it's absent the default is `Europe/London`.

**25.** When someone drops out shortly before a trip, the next person is given the place even minutes before the start, and no organiser is told. There should be a cut-off or a way for them to confirm, and the organiser should hear about late changes so nobody is left behind or expected wrongly.

**Client:** In the last 24 hours, a freed place isn't given automatically. Everyone waiting is emailed, and the first to accept with `POST /trips/{id}/accept` gets it. The window is `late_window_hours` in the config.

**26.** If an organiser cancels the wrong trip it can't be undone, and making a new one loses the sign-up list and waiting order. Organisers should be able to reinstate a cancelled trip and have the people on it told.

**Client:** Fine.

**27.** When someone drops out, is removed or is moved down, no record is kept, so we can't settle "I did sign up" or undo an accidental drop-out. The service should keep a dated history of who joined, left and moved, and who made the change.

**Client:** Fine.

**28.** If writing one email to the outbox fails, the ones already written in that batch stay queued and are written again on every retry, so members could get the same message repeatedly. Each email should be marked as done as soon as it is written.

**Client:** Fine.

**29.** Someone who books or is promoted within a day of a trip gets the confirmation and a reminder at the same moment, and nudging the start time inside that day sends a change notice plus another reminder. They should get one email in those cases.

**Client:** Fine.

**30.** Setting up our 200 members means adding them one call at a time. I should be able to import the whole membership list at once and be told which entries failed and why.

**Client:** Fine.

**31.** All our bookings and members sit in one data folder with no backup or restore, so a disk fault or a mistake would lose every trip list. The service should make regular backups and say how to restore one without re-sending old emails.

**Client:** Fine.

**32.** When a member leaves, their name, email and phone number are kept for ever, even if they never went on a trip. Their contact details should be deleted, or removed after an agreed period, keeping only what past trip records need.

**Client:** A member who leaves is switched off, not deleted. Their past trips still show them, because the club wants its history.

**33.** When a member changes their email address, phone number or name, or becomes (or stops being) an organiser, the service offers no way to edit them, and removing and re-adding them gives them a new record and loses their places and queue positions. An organiser should be able to edit a member in place, and members should be able to correct their own phone number.

**Client:** Fine.

**34.** When an organiser sets up a trip, they can only give a title, start time and number of places. They should also be able to record and later change details such as the meeting point, distance, difficulty, what to bring and roughly when we'll be back, and members should see these in the trip and in its emails.

**Client:** Fine.

**35.** When someone phones or tells an organiser they want to join or drop out, or an organiser needs to take someone off a walk, only the member can do it themselves. An organiser should be able to add or remove any member on a trip, with the usual emails and waiting list moves.

**Client:** Fine.

**36.** When we email trip times, the service shows them in UTC unless someone knows to set a timezone, so in summer a UK club would read times an hour out. Emails should show our local time by default, with the timezone as a clearly documented setting we confirm at setup.

**Client:** Fine.

**37.** When someone drops out shortly before a walk, they can do so right up to the start, the next person is given the place even minutes beforehand, and no organiser is told. We should be able to set a cut-off for sign-ups, drop-outs and promotions (perhaps per trip), and organisers should be told about late drop-outs.

**Client:** No cut-off for signing up or dropping out before the trip starts. In the last 24 hours, a freed place goes to whoever waiting accepts first, through `POST /trips/{id}/accept`. That window is one club-wide setting, `late_window_hours` in the config.

**38.** When we want reminders earlier than the day before, for example two or three days ahead for a trip that needs travel or kit, the service always sends them 24 hours before. We should be able to change this for the club and ideally for each trip.

**Client:** The reminder goes two days before at 09:00 club time, not 24 hours. Both are club settings in `config.json`, as `reminder_days` and `reminder_hour`.

**39.** When the screens are built at their real web address, login emails will still point to https://club.example. The address used in the link should be a setting we can change, keeping the current one as the default.

**Client:** Fine.

**40.** When our club's name or the wording of our emails needs to change, everything is fixed inside the program and signed 'The walking club'. We should be able to set our club's name, a contact for replies and the email wording without having it rebuilt.

**Client:** Fine.

**41.** When we later ask for extra details on members or trips, the service has no way to upgrade the records it has already saved. It should be able to carry our existing members, trips and waiting lists forward through an update without anyone editing or wiping the data.

**Client:** Fine.

**42.** When we start using the service, our roughly 200 members have to be added one at a time and are not told they've been added. We should be able to load the whole membership list in one go, and each new member should get a welcome email explaining how to log in.

**Client:** Fine.

**43.** When members look at the trip list after a few seasons, it returns every past and cancelled trip mixed in with the coming ones. It should show upcoming trips by default, with past ones available separately.

**Client:** Fine.

**44.** When our club is on UK time or anywhere other than UTC, emails show trip times in UTC unless someone remembers to set a timezone, so in summer a UK member could turn up an hour late. Every time in an email should be in our club's own local time by default.

**Client:** Fine.

**45.** When a member phones or tells us in person that they want to come or can't make it, an organiser has no way to sign them up or take them off. Organisers should be able to do both, with the member emailed and the waiting list moving up as usual.

**Client:** Fine.

**46.** When members need to know where to meet, how long the walk is, how hard it is or what to bring, a trip only holds a title, start time and number of places. Organisers should be able to add a meeting place and description that members see in the app and in their emails.

**Client:** Fine.

**47.** When someone changes their phone number or email address, or an organiser needs to fix a typo or make someone an organiser, there is no way to edit a member. The only workaround is to remove and re-add them, which loses their places and queue positions. Details should be editable in place, including the first organiser's placeholder name and blank phone number.

**Client:** Fine.

**48.** When a place comes free shortly before a trip, even minutes before it starts, the next person waiting is put on it automatically and may never see the email, yet is shown as coming. Close to the start we should stop automatic promotion, or ask the person to confirm they can make it.

**Client:** In the last 24 hours there's no automatic promotion. Everyone waiting is emailed, and the first to accept with `POST /trips/{id}/accept` gets the place. The window is `late_window_hours` in the config.

**49.** When someone drops out at the last minute, or a place passes to someone on the waiting list, organisers are told nothing and may set off with an out-of-date list. Organisers should get an email about late changes to who is coming.

**Client:** Fine.

**50.** When an organiser cancels or changes a trip, they can't say why or add any instructions, so members only get a bare notice. The organiser should be able to include a short message, such as "cancelled because of the storm forecast", in that email.

**Client:** Fine.

**51.** When a member opens the list of trips, they get every trip we have ever run, oldest first, including past and cancelled ones. They should see upcoming trips by default, with old ones kept out of the way.

**Client:** Fine.

**52.** The reminder goes only 24 hours before the trip, which is too late for someone to drop out and for the next person to make plans. It should go a few days ahead, for example 48 to 72 hours.

**Client:** Two days before, at 09:00 club time, and only to people with a place. Put it in the config as `reminder_days` and `reminder_hour`.

**53.** When someone signs up or is moved off the waiting list within 24 hours of a trip, they get the confirmation and then a reminder almost at once. They should get just one email that covers both.

**Client:** Fine.

**54.** When a member asks for a login link several times because the emails are slow or lost in spam, after five the service silently sends nothing while still reporting success. They should still be able to get a fresh link after a short wait, so they aren't locked out with no explanation.

**Client:** It's at most 3 links per address per hour, and after that nothing is sent and the reply is the same. Each link lasts 7 days and can be used again, so an earlier email still works.
