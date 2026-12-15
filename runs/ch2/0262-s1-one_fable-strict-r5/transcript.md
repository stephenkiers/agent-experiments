# Questions put to the client, and the client's answers

**Q1.** When a place frees up, should the first person on the waiting list get it automatically and be told by email, or should they be offered it and have to accept?

**A.** They get it automatically and are emailed. It's fair and it's no work for the organiser.

**Q2.** If places are offered rather than given automatically, how long does someone have to accept before it passes to the next person?

**A.** Places aren't offered. A freed place goes straight to the first person waiting, and they're emailed.

**Q3.** How long before the trip starts should the reminder email go out?

**A.** Two days before, at 09:00 club time. That leaves time to fill a freed place before the last 24 hours. Put them in the config as `reminder_days` and `reminder_hour`.

**Q4.** Who should get the reminder: only people with a place, or also people still on the waiting list?

**A.** Only people with a place. It should also tell them how to drop out.

**Q5.** Is there a cut-off before the trip after which members can no longer sign up, or can they sign up until the start time?

**A.** They can sign up until the start time. Nobody can sign up once the trip has started.

**Q6.** Can members drop out right up to the start, or is there a deadline, and should a late drop-out be treated differently (for example, organisers told)?

**A.** There's no deadline before the start. A drop-out inside the last 24 hours is different: the place isn't given out automatically. Everyone waiting is emailed and the first to accept gets it. Telling organisers about late drop-outs I haven't thought about. Your call.

**Q7.** Should the waiting list stop moving people up at some point before the trip, so nobody is given a place at very short notice, and if so how long before?

**A.** Yes, in the last 24 hours. Someone moved up an hour before may never see it, so instead everyone waiting is emailed and the first to accept gets it. Accepting is `POST /trips/{id}/accept`. The hours go in the config as `late_window_hours`.

**Q8.** If an organiser lowers the number of places below the number already going, should we refuse the change, keep everyone and just let nobody new in, or move the latest sign-ups to the waiting list?

**A.** Keep everyone and let nobody new in. The trip is over-full and the organiser sorts it out. The tool doesn't throw anyone off a trip by itself.

**Q9.** If some people are moved back to the waiting list because places were cut, should they go to the front of it, ahead of those already waiting?

**A.** Nobody gets moved back. When places are cut, everyone going keeps their place and the organiser sorts it out.

**Q10.** If an organiser raises the number of places, should people on the waiting list be moved up straight away in order?

**A.** Yes. They move up straight away by the normal rules, and each one gets an email.

**Q11.** When an organiser changes a trip's date or start time, should everyone going keep their place and simply be emailed, or must they confirm again?

**A.** I haven't thought about that. Your call.

**Q12.** If a trip is moved to a new date after the reminder has already gone out, should a new reminder be sent for the new date?

**A.** I haven't thought about that. Your call.

**Q13.** When a trip is cancelled, who should be emailed: people going, people waiting, or both?

**A.** Both. Everyone signed up or waiting gets an email.

**Q14.** Should cancelled trips still appear in the trip list, marked as cancelled, or disappear from it?

**A.** It stays in the list, marked `"cancelled": true`. A trip that vanishes makes people phone.

**Q15.** Can a cancelled trip be reinstated, or is cancelling final?

**A.** I haven't thought about that. Your call.

**Q16.** When a member is removed from the club, should they automatically lose their places on upcoming trips, with those places going to the waiting list?

**A.** Yes. Their places on future trips are freed and passed on to whoever is waiting, by the usual rules.

**Q17.** When a member is removed, should we erase their personal details entirely, or keep a record of them, for example on past trips?

**A.** Keep them. The member is switched off, not deleted, and past trips still show them. The club wants its trip history.

**Q18.** Should a removed member be emailed to say they have been removed, or should it happen silently?

**A.** Silently. The removed member gets no email.

**Q19.** How long should a login link stay valid, and should it work only once?

**A.** Seven days, and it works more than once. Members open mail days late and click twice, and nothing here is worth stealing.

**Q20.** How long should someone stay logged in before needing a new link?

**A.** Ninety days.

**Q21.** If someone asks for a login link with an email that isn't a member's, should we give the same reply as normal and send nothing, so outsiders can't find out who is a member?

**A.** Yes, the exact same reply either way. Otherwise anyone can find out who is in the club.

**Q22.** Can ordinary members see who else is going on a trip, or only the number of places taken?

**A.** A member with a place sees the others going as first name and initial, like "Mary O.". A member without a place sees only how many are going. Phone numbers and full names are for organisers only.

**Q23.** Should a member be able to see their own status on a trip, including their position on the waiting list?

**A.** Yes. They see whether they're going, waiting with their own position, offered, or none, as `me` on the trip. They aren't shown how long the waiting list is or who is on it.

**Q24.** Can organisers sign themselves up for trips like any other member, taking up a place?

**A.** I haven't thought about that. Your call.

**Q25.** Do organisers need to add or remove other people on a trip, for example for a member who phones in?

**A.** Yes. An organiser can sign a member up or drop them out on their behalf by passing `member_id`, and the member is emailed. Some members phone.

**Q26.** Can a member bring a guest or family member who isn't in the club, or is it strictly one place per member?

**A.** One guest per trip. The guest is named and takes a place: send it as `guest_name` on the sign-up. Partners come along, but more than one crowds members out.

**Q27.** Can a member be signed up for two trips that take place on the same day, or should that be prevented?

**A.** I haven't thought about that. Your call.

**Q28.** Is there any limit on how many trips a member can be signed up for, or any priority for certain members, or is it purely first come, first served?

**A.** Purely first come, first served.

**Q29.** If someone drops out and signs up again later, do they go to the back of the queue like anyone new?

**A.** Yes, they go to the back.

**Q30.** Should members get a confirmation email when they sign up, join the waiting list or drop out themselves, or only when something changes that they didn't do?

**A.** I haven't thought about that. Your call.

**Q31.** Should people on the waiting list be emailed each time their position changes, or only when they get a place?

**A.** They must be emailed when they get a place. Emails about position changes I haven't thought about. Your call.

**Q32.** Which trip changes should trigger an email: only the date or time, or also the title and number of places?

**A.** I haven't thought about that. Your call.

**Q33.** Should organisers get emails about a trip, for example when someone drops out or when it fills up?

**A.** I haven't thought about that. Your call.

**Q34.** Can any organiser edit, cancel and view every trip, or only the trips they set up themselves?

**A.** Any organiser can do anything on any trip.

**Q35.** Can organisers remove other organisers, and should we block removing the last one so the club isn't locked out?

**A.** I haven't thought about that. Your call.

**Q36.** Should past trips stay visible in the trip list, and to everyone or only to organisers?

**A.** Past trips are left out of the list unless someone asks for them. Who gets to see them I haven't thought about. Your call.

**Q37.** Should new members get a welcome email when an organiser adds them?

**A.** I haven't thought about that. Your call.

**Q38.** If someone signs up after the normal reminder time has already passed, should they get a reminder straight away or none at all?

**A.** Send them the reminder straight away, once.

**Q39.** What time zone should dates and times in emails be shown in, for example UK local time?

**A.** The club's own time zone, set once in the config as `timezone`. `Europe/London` is the default if it isn't set. Everyone is in one place, so "9:00" must mean 9:00.

**Q40.** Is there a date after which old trip records and members' phone numbers should be deleted for privacy reasons?

**A.** I haven't thought about that. Your call.

**Q41.** If the first person waiting has a guest and needs two places but only one is free, should the place go to the next person who fits, be held until two are free, or be given to the member without their guest?

**A.** It goes to the next person who fits. The pair stays first in line and moves up when two places are free, because an empty seat is worse than a skipped turn.

**Q42.** If a member signs up with a guest and only one place is left, should both go on the waiting list together, or should the member get the place and the guest miss out?

**A.** They go on the waiting list together. A member and their guest are one booking, and the guest never holds or waits for a place alone.

**Q43.** In the last 24 hours, if a freed place has been offered to everyone waiting and nobody has accepted yet, can a member who wasn't on the waiting list sign up and take it, or must they join the waiting list, where they can accept it too?

**A.** I haven't thought about that. Your call.

**Q44.** In the last 24 hours, if one place is offered and someone waiting with a guest wants it, can they accept it for themselves alone, or can they only accept when there is room for both?

**A.** I haven't thought about that. Your call.

**Q45.** If an organiser raises the number of places, or removes a member, in the last 24 hours, should those places also be offered to everyone waiting (first to accept gets it) rather than given out in order?

**A.** Yes. Places freed by removing a member, or added by raising the number, follow the same rules as any freed place. In the last 24 hours that means everyone waiting is emailed and the first to accept gets it.

**Q46.** Once someone has accepted a late place, should the others who were offered it be emailed to say it has gone, or only be told if they try to accept?

**A.** They're emailed as soon as it's taken, so nobody is left thinking they might still get it. If someone tries to accept after that, they're told plainly the place has gone.

**Q47.** Can a member who already has a place add, change or drop their guest later without losing their own place, and if they add one when the trip is full, what should happen?

**A.** They keep their place, and adding a guest is just another `POST /trips/{id}/signup` with `guest_name`. If the trip is full it's refused with a plain message and their booking stays as it was, because a guest never waits alone. Changing or dropping the guest I haven't thought about. Your call.

**Q48.** When an organiser signs up a member who has phoned in and the trip is full, should that member join the back of the waiting list like anyone else, or may the organiser put them straight on the trip and make it over-full?

**A.** They join the back of the waiting list like anyone else. It's first come, first served, whoever does the signing up.

**Q49.** How should guests appear to members who have a place: as first name and initial like members, as just "guest of Mary O.", or not at all?

**A.** I haven't thought about that. Your call.

**Q50.** Does a trip need any details beyond title, start time and places, such as a meeting point, description or leader's contact, to show to members and include in the reminder?

**A.** I haven't thought about that. Your call.

**Q51.** If a removed member rejoins and an organiser adds them again with the same email, should their old record and trip history be switched back on, or should they start as a new member?

**A.** I haven't thought about that. Your call.

**Q52.** Who should be able to correct a member's name, phone or email address: the member themselves, only organisers, or both?

**A.** I haven't thought about that. Your call.

**Q53.** Can organisers still add or drop people after a trip has started, so that the history shows who actually came, or should the list be frozen at the start time?

**A.** Once a trip has started, nobody drops out and nobody joins part-way, and it's refused with a plain message. The record shows who was going. Money and who actually turned up are the trip organiser's business, not the tool's.

**Q54.** Do you have an existing list of the 200 members, such as a spreadsheet, that needs loading in one go, or will organisers add them one at a time?

**A.** I haven't thought about that. Your call.
