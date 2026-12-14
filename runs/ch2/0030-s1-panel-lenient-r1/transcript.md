# Questions put to the client, and the client's answers

**Q1.** When a place frees up on a full trip, should the first person waiting get it automatically (and be emailed), or be offered it and have to confirm within a time limit?

**A.** Automatically. The first person waiting gets the place and is emailed. It's fair, and the organiser has nothing to do.

**Q2.** Can members drop out at any time before the trip, or is there a deadline after which they must contact an organiser (and should there be any other limits on late or repeated drop-outs)?

**A.** They can drop out any time before the trip without phoning anyone. I haven't thought about limits on late or repeated drop-outs. Your call.

**Q3.** Is there a cut-off before the trip after which nobody is moved up from the waiting list automatically, and if so how long before?

**A.** Yes, in the last 24 hours nobody is moved up automatically. Everyone waiting is emailed, and the first to accept with `POST /trips/{id}/accept` gets the place. Someone moved up an hour before may never see the mail, and the seat goes empty. The 24 is `late_window_hours` in the config.

**Q4.** Should signups close at some point, such as when the trip starts or a set time before it, or do organisers need to set opening and closing dates for each trip?

**A.** Sign-ups close when the trip starts. I haven't thought about organisers setting their own opening and closing dates. Your call.

**Q5.** Who should see other members' names on a trip: only organisers (members see just the trip details, numbers and their own status), or can members see who else is going?

**A.** A member who has a place sees the others going as first name and initial, like "Mary O.", in a `going` list. Full names are for organisers only. A member without a place sees only how many are going.

**Q6.** Should phone numbers be visible only to organisers (and each member to themselves), or may a trip leader or other members see them, for example to arrange lifts?

**A.** Organisers only. The committee doesn't want phone numbers getting around.

**Q7.** Can organisers add or remove a particular member on a trip themselves, for example for someone who phones in or doesn't use email?

**A.** Yes. An organiser can sign a member up or drop them out on their behalf, with `member_id` in the body, and the member is emailed. Some members phone rather than use the site.

**Q8.** If an organiser adds someone to a full trip, may they go over the number of places, or must that person join the waiting list?

**A.** I haven't thought about that. Your call.

**Q9.** If an organiser reduces the places below the number already going, should the change be refused, should everyone keep their place (trip over-full), or should the latest signups move to the front of the waiting list?

**A.** Everyone keeps their place. The trip is over-full, takes no more sign-ups, and the organiser sorts it out. The tool doesn't throw anyone off a trip by itself.

**Q10.** Do members need to bring guests or sign up a partner, taking more than one place, now or later?

**A.** Yes. A member may bring one guest per trip. The guest is named, sent as `guest_name`, and takes a place. Partners come along, but more than one guest would crowd members out.

**Q11.** Do any members share an email address, such as couples or families, and if so must each be able to sign up separately?

**A.** Every member must have their own address. A second member with the same address is refused, and addresses are compared ignoring case and spaces.

**Q12.** Should organisers be able to make other members organisers or remove that role, can every organiser do this (including to the first one), and can any organiser manage any trip?

**A.** Any organiser can manage any trip. I haven't thought about who can make or remove organisers. Your call.

**Q13.** Besides members and organisers, is there another role, such as a named trip leader who counts towards the places or can see or manage only their own trips?

**A.** No, just members and organisers. Each trip has `contacts` chosen from the organisers, starting with whoever made it, but that isn't a separate role.

**Q14.** Which changes should email people (for example title, start time, number of places or cancellation), and should they go to those going, those waiting, or both?

**A.** A cancellation goes to everyone signed up or waiting, because a trip that vanishes makes people phone. I haven't thought about other changes. Your call.

**Q15.** How long before a trip should the reminder go out, is one enough, and might organisers want to change this club-wide or per trip?

**A.** One reminder, 2 days before at 09:00 club time. Two days leaves time to fill a freed place before the 24-hour rule starts. Organisers can change it club-wide with `reminder_days` and `reminder_hour` in the config. I haven't thought about per trip.

**Q16.** Should people on the waiting list also get a reminder or other message before the trip, or only those with a place?

**A.** Only people with a place get the reminder.

**Q17.** Do trips need more details than title, start time and places, such as meeting point, description, difficulty, cost, end time or what to bring?

**A.** I haven't thought about that. Your call.

**Q18.** When a member is removed from the club, should they be taken off all upcoming trips (with waiting people moved up), logged out, have unused login links cancelled, and be emailed about it?

**A.** Yes. They're switched off so they can't log in, and their places on future trips are freed and passed on to whoever is waiting. They don't get an email about it.

**Q19.** When a member is removed, should their personal details be erased entirely or kept on past trip records, and if kept, for how long?

**A.** They're switched off, not deleted, and past trips still show them, because the club wants its trip history. I haven't thought about how long to keep them. Your call.

**Q20.** How long should an emailed login link stay usable, and should it work only once (bearing in mind that some email scanners open links before the person does)?

**A.** Seven days, and it can be used more than once. Members open mail days late and click twice, and nothing here is worth stealing.

**Q21.** How long should a member stay logged in before needing a new link, and do they need a way to log out, including from all devices?

**A.** 90 days. I haven't thought about logging out. Your call.

**Q22.** Can only people an organiser has added request a login link, with unknown addresses getting the same response and no email, so outsiders can't join or find out who is a member?

**A.** Yes. Only people an organiser has added can log in, and nobody registers themselves. An unknown address gets exactly the same reply and no mail, so nobody can find out who's in the club.

**Q23.** Do you have an existing list of the 200 or so members to load in one go, or will organisers add them one at a time?

**A.** I haven't thought about that. Your call.

**Q24.** Should members be able to view, correct or delete their own details (such as name and phone number), or will an organiser do that for them?

**A.** I haven't thought about that. Your call.

**Q25.** What time zone should times in emails be shown in?

**A.** The club's own time zone, set once as `timezone` in the config (`Europe/London` if absent), in everything sent and shown. Everyone is in one place, so "9:00" must mean 9:00.

**Q26.** Which booking rules, such as deadlines or booking limits, might the committee want to change later?

**A.** Put the club's numbers in `DATA_DIR/config.json`, not in code: reminder days and hour, the late window in hours, and the guest limit. They'll be argued about at the next committee meeting. Ask me about specifics.

**Q27.** Is there any limit on how many upcoming trips one member can book, to share places fairly?

**A.** I haven't thought about that. Your call.

**Q28.** Should members be prevented or warned when signing up for two trips that clash in time?

**A.** I haven't thought about that. Your call.

**Q29.** If an organiser adds places, should waiting members be moved in automatically, in order?

**A.** Yes. They move up by the normal rules, in order, and are emailed.

**Q30.** Should someone who drops out and signs up again go to the back of the waiting list?

**A.** Yes, they go to the back.

**Q31.** If someone gets a place after the reminder time has already passed, should they get the reminder straight away?

**A.** Yes. The reminder goes to them at once, one time.

**Q32.** If an organiser changes a trip's start time after reminders have gone out, should people be reminded again before the new time?

**A.** I haven't thought about that. Your call.

**Q33.** Should members get a confirmation email for things they do themselves (signing up, joining the waiting list, dropping out), or only for things that happen to them?

**A.** I haven't thought about that. Your call.

**Q34.** Should organisers get emails, such as when someone drops out or a trip fills up, and if so should they go to all organisers or just the one who set the trip up?

**A.** I haven't thought about that. Your call.

**Q35.** Do you need a record of who signed up, dropped out or changed what and when, visible to organisers, and for how long should it be kept?

**A.** Yes. Anything an organiser does for someone else, or to a trip, is recorded with who and when, and organisers can read it at `GET /log`. When a member says "I never dropped out", someone has to be able to check. I haven't thought about how long to keep it.

**Q36.** Should a member be able to see, for each trip, whether they are going or waiting and their position in the queue?

**A.** Yes. A member sees their own state, under `me`: going, waiting with their own position, offered, or none. They aren't shown how long the waiting list is or who's on it.

**Q37.** Should we limit how often login links can be requested for one address (for example 5 per hour), so nobody's inbox gets flooded?

**A.** Yes, but three an hour per address, not five. The reply looks the same either way; the extra ones just send no mail.

**Q38.** Should cancelled trips still appear in the list, marked as cancelled, or disappear?

**A.** They stay in the list marked `cancelled: true`. A trip that vanishes makes people phone.

**Q39.** Can a mistakenly cancelled trip be reinstated, or is cancellation final, with organisers creating a new trip instead?

**A.** I haven't thought about that. Your call.

**Q40.** Should members be emailed when a new trip is opened for sign-ups?

**A.** I haven't thought about that. Your call.

**Q41.** If a member with a guest needs two places and only one is free (at sign-up, or when moving up from the waiting list), what should happen: pass over them to the next person who fits, hold the place until two are free, or give the member the place and leave the guest waiting?

**A.** They stay first in line and move up when two places are free. Meanwhile, someone behind them who needs only one place gets the free one. An empty seat is worse than a skipped turn.

**Q42.** In the last 24 hours, if a place is free while others are still waiting, can a member who isn't on the waiting list sign up and take it directly, or is it reserved for those waiting to accept?

**A.** I haven't thought about that. Your call.

**Q43.** Can a member who is already going or waiting add, remove or rename a guest later without losing their own place or spot in the queue, and if they add one to a full trip, does the guest wait?

**A.** If they add a guest when the trip is full, it's refused with a plain message and their own booking stays as it was. A guest never waits alone. Adding a guest is a second `POST /trips/{id}/signup` with `guest_name`. I haven't thought about removing or renaming a guest. Your call.

**Q44.** When an organiser signs someone up for a trip that has people waiting, may they put that person straight into a free or extra place (ahead of the queue, even over the limit), or must the person wait their turn?

**A.** I haven't thought about that. Your call.

**Q45.** What should ordinary members see of a trip's contacts (first name and initial, full name, email, phone), given that phone numbers are otherwise for organisers only?

**A.** I haven't thought about that. Your call.

**Q46.** In the list of who's going that members with a place see, should guests appear, and if so by shortened name or just as something like "Mary O.'s guest"?

**A.** I haven't thought about that. Your call.

**Q47.** Does any member need to be left off the names that other members see (for example for personal safety), or is it fine for everyone with a place to be listed as first name and initial?

**A.** I haven't thought about that. Your call.

**Q48.** Should the trip contacts be emailed when someone drops out late or a place goes unfilled in the last 24 hours, so they aren't caught out on the day?

**A.** Yes, if a place is still empty a set number of hours before the start, the trip's contacts get one email. That's `empty_place_alert_hours` in the config, 6 unless changed. I haven't thought about emailing them for each late drop-out. Your call.

**Q49.** After a trip has started, should it be frozen (no drop-outs, edits or cancellation), or do organisers need to correct who actually went?

**A.** Once it has started, dropping out is refused with a plain message saying the trip has started, and they still show as going. Nobody joins part-way either. I haven't thought about edits, cancelling or correcting who went. Your call.

**Q50.** When the committee changes a number in `config.json`, should it apply to trips and waiting lists that already exist, or only to trips created afterwards?

**A.** I haven't thought about that. Your call.

**Q51.** Do you expect any trip to need its own rules, such as a different guest limit, late window or reminder time from the club-wide one?

**A.** I haven't thought about that. Your call.

**Q52.** If an organiser enters a wrong email address or a member changes theirs, how should it be fixed: editing the member (keeping their trips and history), or removing and re-adding them?

**A.** I haven't thought about that. Your call.

**Q53.** If someone who was removed rejoins the club, should adding the same email address switch their old record and history back on?

**A.** I haven't thought about that. Your call.

**Q54.** If a former member or a guest asks for their personal details to be erased, should organisers be able to blank their name, email and phone while keeping the anonymous trip history?

**A.** I haven't thought about that. Your call.

**Q55.** Are you likely to start charging for trips or taking deposits, so that having a place might later depend on having paid?

**A.** I haven't thought about that. Your call.
