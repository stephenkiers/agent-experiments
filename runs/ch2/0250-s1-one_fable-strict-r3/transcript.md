# Questions put to the client, and the client's answers

**Q1.** When someone with a place drops out, should the first person on the waiting list get the place automatically and be emailed, or should they be offered it and have to accept?

**A.** Automatically. The first person waiting gets the place and is emailed. It's fair and it's no work for the organiser.

**Q2.** How long before the trip starts should the reminder email go out (for example 24 hours, 48 hours)?

**A.** Two days before, at 09:00 club time. That leaves time to fill a freed place before the last 24 hours. Put both in the config as `reminder_days` and `reminder_hour`.

**Q3.** Who should get the reminder: only people with a place, or also people still on the waiting list (perhaps with different wording)?

**A.** Only people with a place. It should also tell them how to drop out.

**Q4.** Is there a cut-off for signing up before a trip, or can members sign up right until the start time?

**A.** They can sign up right until the start time. After that it's refused.

**Q5.** Can members drop out right up until the start, or is there a deadline after which they must contact an organiser?

**A.** Yes, they can drop out right up until the start. There's no earlier deadline.

**Q6.** Should the waiting list keep moving people up automatically right until the trip starts, or stop some time before so nobody gets a place at too short notice?

**A.** In the last 24 hours a freed place isn't handed out automatically. Everyone waiting is emailed, and the first to accept gets it, through `POST /trips/{id}/accept`. Someone moved up an hour before may never see the email, and then the seat goes empty. The hours go in the config as `late_window_hours`.

**Q7.** If an organiser reduces the places below the number already going, what should happen: refuse the change, keep everyone and let the trip be over-full, or move the latest sign-ups to the waiting list?

**A.** Keep everyone and let the trip be over-full. It takes no more sign-ups, and the organiser sorts it out. The tool doesn't throw anyone off a trip by itself.

**Q8.** If people are moved from going to waiting because places were reduced, should they go to the front of the waiting list, ahead of those already waiting?

**A.** That doesn't happen. Nobody is moved off the trip when places are cut, so nobody goes back to the waiting list.

**Q9.** If an organiser increases the places, should people on the waiting list be moved up automatically and emailed?

**A.** Yes. They move up by the normal rules and are emailed.

**Q10.** When a trip's start time changes, who should be emailed: those going, those waiting, or both?

**A.** I haven't thought about that. Your call.

**Q11.** If a trip is moved to a new date after the reminder has already gone out, should a fresh reminder be sent for the new date?

**A.** I haven't thought about that. Your call.

**Q12.** Should people be emailed if only the title of a trip changes?

**A.** I haven't thought about that. Your call.

**Q13.** When a trip is cancelled, should both the people going and the people waiting be emailed?

**A.** Yes, everyone signed up or waiting gets an email. A trip that just vanishes makes people phone.

**Q14.** Should cancelled trips still appear in the trip list (marked as cancelled), or disappear from it?

**A.** It stays in the list, marked cancelled with `"cancelled": true`. If it disappears, people phone.

**Q15.** Should trips that have already happened still appear in the trip list, for everyone or only for organisers?

**A.** Past trips are left out of the list unless someone asks for them. I haven't thought about whether that differs for organisers. Your call.

**Q16.** When a member is removed from the club, should they automatically lose their places on upcoming trips, with the next person waiting moved up?

**A.** Yes. Their places on future trips are freed and go to the next people waiting in the usual way. Those places must go to others.

**Q17.** When a member is removed, should their personal details (name, phone, email) be erased completely, or kept for past trip records?

**A.** Keep them. A removed member is switched off, not deleted, and past trips still show them. The club wants its trip history.

**Q18.** Should a removed member be emailed to say they have been removed, or should it be silent?

**A.** Silent. The removed member gets no email.

**Q19.** How long should a login link stay valid, and should it work only once?

**A.** Seven days, and it can be used more than once. Members open their email days late and click twice, and nothing here is worth stealing.

**Q20.** How long should someone stay logged in before needing a new link?

**A.** Ninety days.

**Q21.** If someone asks for a login link with an email address that isn't a member's, should we give the same reply as normal and send nothing, so outsiders cannot find out who is a member?

**A.** Yes. Give exactly the same reply either way, otherwise anyone can find out who's in the club.

**Q22.** Can ordinary members see who else is going on a trip, or should names and phone numbers be visible only to organisers?

**A.** A member with a place sees the others going as first name and initial, like "Mary O.", in a `going` list. Full names and phone numbers are for organisers only. A member without a place sees only how many are going. Phone numbers must not get around.

**Q23.** Should ordinary members be able to see how many people are on the waiting list, and their own position in it?

**A.** They see their own position and nothing more. They don't see how long the list is or who's on it. Put it under `me`, with `status` and `position` when they're waiting. Organisers see all of it.

**Q24.** Should a member get a confirmation email when they sign up, join the waiting list or drop out themselves, or only when something changes that they did not do?

**A.** I haven't thought about that. Your call.

**Q25.** Should organisers be emailed when things happen on a trip, such as someone dropping out or the trip filling up?

**A.** I haven't thought about that. Your call.

**Q26.** Can organisers also sign up for trips themselves, taking a place like any other member?

**A.** I haven't thought about that. Your call.

**Q27.** Can any organiser change or cancel any trip, or only the organiser who created it?

**A.** Any organiser can do anything on any trip. There are six of them and they cover for each other.

**Q28.** If someone drops out and then signs up again, should they go to the back of the queue like anyone new?

**A.** Yes, they go to the back like anyone new.

**Q29.** If a member signs up for a trip that starts within the reminder period, should they get a reminder straight away or none at all?

**A.** Straight away, once. They should get it even though they joined after the reminder time.

**Q30.** If someone on the waiting list gets a place after the reminders have gone out, is the email saying they have a place enough, or should they also get a reminder?

**A.** They also get the reminder, sent at once and only one time.

**Q31.** Can a member be signed up for two trips that take place at the same time or on the same day, or should that be refused?

**A.** I haven't thought about that. Your call.

**Q32.** If members are still on the waiting list when the trip starts, should they be emailed to say they did not get a place?

**A.** I haven't thought about that. Your call.

**Q33.** Which time zone should dates and times be shown in within emails (for example UK local time)?

**A.** The club's own time zone, set once, in everything that's sent and shown. Everyone is in one place, so "9:00" must mean 9:00. It's `timezone` in the config, `Europe/London` if it isn't set.

**Q34.** Should a new member get a welcome email when an organiser adds them?

**A.** I haven't thought about that. Your call.

**Q35.** Do organisers need to sign up or remove a member from a trip on that member's behalf, for example when someone phones in?

**A.** Yes. Some members phone. An organiser can sign them up or drop them out by passing `member_id`, and the member is emailed.

**Q36.** Can an organiser remove another organiser, and should the system refuse to remove the last remaining one?

**A.** I haven't thought about that. Your call.

**Q37.** Do you need to correct a member's name, phone or email, or make an existing member an organiser, after they have been added?

**A.** I haven't thought about that. Your call.

**Q38.** Can a cancelled trip ever be reinstated, or is cancelling final?

**A.** I haven't thought about that. Your call.

**Q39.** Should organisers be prevented from creating a trip with a start time in the past, or from editing a trip that has already started?

**A.** I haven't thought about that. Your call.

**Q40.** How long should records of past trips and who went on them be kept before being deleted?

**A.** I haven't thought about that. Your call.

**Q41.** In the last 24 hours, if a freed place is still open and people are waiting, can a member who isn't on the waiting list sign up and take it, or is it only for those already waiting (with newcomers joining the list)?

**A.** I haven't thought about that. Your call.

**Q42.** If an organiser increases the places during the last 24 hours, should the new places go to the first people waiting automatically, or be emailed to everyone waiting so the first to accept gets them, as with a freed place?

**A.** I haven't thought about that. Your call.

**Q43.** In the last 24 hours, if someone on the waiting list phones in, can an organiser accept the freed place for them, and may that person be anywhere on the list?

**A.** I haven't thought about that. Your call.

**Q44.** Do any members, such as couples, share one email address? If so, how should we tell them apart when they log in, or can we insist on a different address for each member?

**A.** Every member has their own address, so you can insist on it. Compare addresses ignoring case and spaces, and refuse a second member with the same one.

**Q45.** If a removed member rejoins the club later with the same email address, should they get their old record and trip history back, or start as a new member?

**A.** I haven't thought about that. Your call.

**Q46.** When a member is removed, should they be logged out immediately, with any login links they already have no longer working?

**A.** Yes. A removed member is switched off and can't log in any more.

**Q47.** After a trip has started, should organisers still be able to correct who was on it, for example by removing a no-show or adding someone who turned up, or is the list fixed at the start time?

**A.** I haven't thought about that. Your call.

**Q48.** Should organisers be able to see who dropped out of a trip and when, or only who is currently going and waiting?

**A.** I haven't thought about that. Your call.

**Q49.** When a freed place in the last 24 hours has been taken, should the others waiting be emailed that it's gone, or is it enough that they're told so if they try to accept?

**A.** Email them. As soon as the place is taken, everyone else who was offered it gets an email saying it's gone.

**Q50.** Should emails about a trip give members a person to contact, such as an organiser's name, email or phone number? If so, whose details may we show?

**A.** Replies go to a person, never a no-reply address. Each mail's `reply_to` lists the trip's `contacts`, the organisers looking after it. If there are none left, it uses the `club_contact` from the config. They reply to emails, so a person has to get them.

**Q51.** Who will change the settings such as reminder days, reminder hour, late window and time zone: a technical person editing a file on the server, or organisers through the screens being built?

**A.** They live in a file, `DATA_DIR/config.json`, not in the code, and it's read at start. The numbers will be argued about at the next committee meeting, so they have to be easy to change.
