# Questions put to the client, and the client's answers

**Q1.** When a place frees up (someone drops out, or an organiser adds places), should the first person waiting get it automatically and be told by email, or be offered it and have to accept, and if so within how long?

**A.** It goes automatically to the first person waiting, and they get an email telling them. That's fair, and it's no work for the organiser. The same goes when an organiser adds places: people move up by the normal rule, with an email.

**Q2.** If an organiser reduces the number of places below the number already going, what should happen: refuse the change, keep everyone and let no one new in, or move the latest sign-ups to the waiting list (and if so, to the front or the back of it)?

**A.** Keep everyone. Nobody is removed or moved to the waiting list. The trip is over-full and takes no more sign-ups, and the organiser sorts it out. The tool doesn't throw anyone off a trip by itself.

**Q3.** Until when can members sign up or drop out by themselves: right up to the start time, or is there an earlier cut-off for either, after which they must contact an organiser?

**A.** Right up to the start time. Once the trip has started, nobody can sign up.

**Q4.** Is there a point before the trip (for example the evening before, or the start time) after which people on the waiting list should no longer be moved up automatically, and what should happen to a free place then?

**A.** Yes. In the last 24 hours, a freed place isn't handed out automatically. Everyone waiting gets an email, and the first to accept gets it, with `POST /trips/{id}/accept`. Someone moved up an hour before might never see it, and then the seat goes empty. The 24 is `late_window_hours` in the config.

**Q5.** How long before a trip should the reminder email go out, is it the same for every trip, and might you want more than one reminder per trip?

**A.** One reminder, two days before, at 09:00 club time. Two days leaves time to fill a freed place before the 24-hour rule starts. It's the same for every trip, set in the config as `reminder_days` and `reminder_hour`. Just the one reminder.

**Q6.** Who should get the reminder: only people with a place, or also organisers and those still waiting? Should people still waiting be told that they did not get a place?

**A.** Only people with a place get it, and it tells them how to drop out. As for telling people still waiting that they didn't get a place, I haven't thought about that. Your call.

**Q7.** When a trip is cancelled or its start time changes, should both those going and those waiting be emailed? After a date change, does everyone keep their place automatically, or must they confirm?

**A.** When a trip is cancelled, yes, everyone going and everyone waiting gets an email. The trip also stays in the list marked `cancelled: true`. For a change of start time, I haven't thought about that. Your call.

**Q8.** When a member is removed from the club, should they lose their places on all upcoming trips, with those places going to the next people waiting?

**A.** Yes. Their places on future trips are freed and passed on to the people waiting in the usual way. The member is switched off, not deleted.

**Q9.** What should an ordinary member see when looking at a trip: their own status (going, or waiting and at what position), who else is going, or only the number of places taken?

**A.** They see their own status in a `me` field: going, waiting with their own position, offered, or none. They don't see how long the waiting list is or who's on it. Someone with a place sees the others going as first name and initial, like "Mary O.". Someone without a place only sees how many are going.

**Q10.** Can any organiser change or cancel any trip and see its list of people, or only the organiser who created it?

**A.** Any organiser can do anything on any trip. There are only six of them, and they cover for each other.

**Q11.** Do organisers need to add or remove people on a trip on their behalf, for example for members who phone instead of using the site?

**A.** Yes. An organiser can sign a member up or drop them out on their behalf by passing `member_id`, and the member gets an email. Some of them phone rather than use the site.

**Q12.** Is the waiting list strictly first come, first served, with anyone who drops out and signs up again going to the back, or should organisers be able to move people up or give some people priority?

**A.** Strictly first come, first served. Someone who drops out and signs up again goes to the back. Letting organisers reorder people or give priority is something I haven't thought about. Your call.

**Q13.** Should a cancelled trip still appear in the trip list, marked as cancelled, with its sign-ups visible to organisers? Can a cancellation ever be undone, and would people then get their places back?

**A.** Yes, it stays in the list marked cancelled. A trip that vanishes makes people phone. Undoing a cancellation is something I haven't thought about. Your call.

**Q14.** When a member is removed, should their name, phone number and email be erased completely, or kept on the records of past trips? If they rejoin later, do they start afresh or get their old history back?

**A.** Keep them. A removed member is switched off, not deleted, and past trips still show them, because the club wants its trip history. Rejoining later is something I haven't thought about. Your call.

**Q15.** How long should an emailed login link work, and should it work only once, bearing in mind that some email programs open links automatically and could use it up?

**A.** Seven days, and it can be used more than once. Members open their email days late and click things twice, and nothing here is worth stealing.

**Q16.** How long should someone stay logged in before needing a new link, and should they (or an organiser for them) be able to log out everywhere, for example after losing a phone?

**A.** 90 days. Logging out everywhere is something I haven't thought about. Your call.

**Q17.** If someone asks for a login link with an email address that is not a member's, should they see the same reply as a member, with no email sent, so that nobody can find out who is in the club?

**A.** Yes, the same reply either way, and no email goes out. Otherwise anyone could find out who's in the club.

**Q18.** If a trip is moved to a new date after the reminder has gone out, should a new reminder be sent? If someone gets a place after the reminder time has passed, should they get a reminder straight away, or is the email confirming their place enough?

**A.** A new reminder after a date change is something I haven't thought about. Your call. If someone gets a place after the reminder time has passed, they get the reminder straight away, once.

**Q19.** Should members get emails for things they do themselves (signing up, joining the waiting list, dropping out), for moving up the waiting list, and for being added to the club, or only when they gain a place or something else changes without them acting?

**A.** I haven't thought about that. Your call.

**Q20.** Should people be emailed when only a trip's title changes, or when only the number of places changes without affecting them?

**A.** I haven't thought about that. Your call.

**Q21.** Should organisers be emailed when someone signs up or drops out, especially for late drop-outs just before a trip, or will they just check the list?

**A.** I haven't thought about that. Your call.

**Q22.** Can organisers also sign up for trips as participants, and does an organiser leading a trip take up one of the places?

**A.** I haven't thought about that. Your call.

**Q23.** Can an organiser make an existing member an organiser, take that role away, or remove another organiser, and should the system refuse to remove the last one so the club can't be locked out?

**A.** I haven't thought about that. Your call.

**Q24.** Who should be able to correct a member's name, phone number or email address later: the member, an organiser, or both? Bear in mind that whoever controls the email address can log in as that person.

**A.** I haven't thought about that. Your call.

**Q25.** Should a removed member be logged out immediately, with any unused login link no longer working, and should they get an email saying they were removed and have lost their places?

**A.** Yes. Once they're removed they can't log in any more. They don't get an email about it.

**Q26.** Which time zone should dates and times in emails be shown in, and will trips ever start in a different one?

**A.** The club's own time zone, set once as `timezone` in the config, in everything sent and shown. Everyone is in one place, so "9:00" has to mean 9:00.

**Q27.** Should past trips stay visible to everyone, only to organisers, or not at all, and how long should they and their attendance lists be kept before being deleted?

**A.** Past trips are left out of the list unless someone asks for them. How long to keep them is something I haven't thought about. Your call.

**Q28.** Once a trip has started, should it be frozen, or can organisers still change or cancel it? Should creating a trip with a start date in the past be refused as a mistake?

**A.** I haven't thought about that. Your call.

**Q29.** Can a member be signed up for two trips that overlap or take place on the same day, or should that be refused or warned about? Should there be a limit on how many trips they can be signed up for at once?

**A.** I haven't thought about that. Your call.

**Q30.** Will it always be one person, one place, or might members be allowed to bring a guest or book more than one place?

**A.** A member may bring one guest per trip. The guest is named in `guest_name` and takes a place. Partners come along, and more than one guest would crowd members out.

**Q31.** Beyond title, start time and places, what details do trips and their emails need, such as meeting point, description, what to bring, difficulty, cost or end time? May emails include an organiser's name or phone number?

**A.** The extra trip details are something I haven't thought about. Your call. Emails should come from a named person, and replies go to the trip's organisers through `reply_to`, never a no-reply address.

**Q32.** Do members know and agree that organisers can see their phone number, or may they hide it? Should organisers see contact details for all members or only for people on each trip, and should that access end some time after the trip?

**A.** Phone numbers are for organisers only. The committee worries about them getting around. Hiding them, and how long access lasts, are things I haven't thought about. Your call.

**Q33.** Do you have members under 18, or do you expect to hold sensitive information such as medical notes or emergency contacts, that would need extra protection?

**A.** I haven't thought about that. Your call.

**Q34.** If an organiser adds someone whose email address is already in use, should that be refused or update the existing member's details? Do any members, such as couples or families, share an email address?

**A.** Refuse it. Every member has their own address, and addresses are compared ignoring case and spaces. So couples can't share one.

**Q35.** Do you want a record of who did what and when (sign-ups, drop-outs, changes by organisers) so that disputes can be settled, and who should be able to see it?

**A.** Yes. Anything an organiser does for someone else, or to a trip, is recorded with who did it and when. Organisers can read it at `GET /log`. When a member says "I never dropped out", someone has to be able to check.

**Q36.** Should we limit how many login links can be requested for one address in a short time, for example 5 in 15 minutes? If several are requested, should the older ones keep working or only the newest?

**A.** Yes, at most 3 per address per hour, so nobody can fill a member's inbox. Whether the older links keep working is something I haven't thought about. Your call.

**Q37.** Who will look after the running service and its backups after handover, and how technical are they? How much recent data could you stand to lose if the machine failed, and should reminders missed during an outage be sent late if the trip hasn't started?

**A.** Who looks after it is something I haven't thought about. Your call. A sign-up that's been confirmed must never be lost, even if the machine dies. Each reminder goes out exactly once, even around a restart.

**Q38.** Do you have an existing member list, such as a spreadsheet, that will need importing, or other systems this will need to exchange data with later?

**A.** Importing a spreadsheet is something I haven't thought about. Your call. The national association plans one login for all clubs, so how people log in needs to be swappable by a setting, `AUTH=header`.

**Q39.** What club name, sign-off, contact address, web address and language should emails use, and who should be able to change their wording, with or without a programmer?

**A.** The club name and contact address go in the config as `club_name` and `club_contact`. The wording of each email lives in its own file under `templates/`, so the secretary can change it without a programmer. Sign-off, web address and language are things I haven't thought about. Your call.

**Q40.** Which of these do you expect to need later: payments or deposits, repeating trips set up in one go, text or WhatsApp messages, members choosing which emails they get, growth well beyond 200 members, or other clubs sharing the service?

**A.** The club will move to a proper mail service later, so how mail is sent should be swappable by a setting, `MAIL_SENDER`. The rest I haven't thought about. Your call.

**Q41.** If one place frees up and the first person waiting has a guest (so needs two), should they keep their turn while the place stays empty, should the place go to the next person who fits, or should they be offered it without their guest?

**A.** The place goes to the next person who needs just one, and the pair stays first in line for when two places are free. An empty seat is worse than a skipped turn.

**Q42.** In the last 24 hours, if a place is free and people on the waiting list have been emailed but nobody has accepted yet, can a member who isn't on the waiting list sign up and take it straight away, or is it only for those waiting?

**A.** I haven't thought about that. Your call.

**Q43.** If a member signs up with a guest and only one place is left, should both go on the waiting list together, should the member get the place while the guest waits, or should the sign-up be refused with an explanation?

**A.** They go on the waiting list together, as one booking. The guest never holds a place on their own, so we don't split them.

**Q44.** Can a member add, change or remove their guest after signing up without losing their own place or their position on the waiting list? If they add a guest when the trip is full, should that be refused, or should the guest wait for a place?

**A.** Changing or removing a guest afterwards is something I haven't thought about. Your call. Adding a guest when the trip is full is refused with a plain message, and their booking stays as it was. A guest never waits alone. Adding one later is just a second `POST /trips/{id}/signup` with `guest_name`.

**Q45.** You said replies go to 'the trip's organisers': is that the organiser who created the trip, all six organisers, or one or more people named on each trip (and can that be handed to someone else later)? And whose name should the emails come from?

**A.** Each trip has its own list of `contacts`, chosen from the organisers. It starts as the organiser who made the trip and can be changed with `PATCH /trips/{id}`. Replies go to everyone on that list, and if it's empty they go to `club_contact` from the config. Whose name the emails come from is something I haven't thought about. Your call.

**Q46.** For the national association's login (`AUTH=header`), which header will it send, will it identify a person by email address or something else such as a membership number, and should someone who isn't yet in your member list be refused or added automatically?

**A.** It sends the member's email address in the `X-Member-Email` header, with `AUTH=header`. Anyone who isn't already in our member list is refused, because only people an organiser has added can use it.

**Q47.** You said a confirmed sign-up must never be lost, even if the machine dies. Is there a second place we can continuously copy the data to, such as another disk, a network folder or another machine, and is losing the last few minutes acceptable if that copy lags?

**A.** A second place to copy to is something I haven't thought about. Your call. But a sign-up we've confirmed must not be lost, so losing the last few minutes isn't acceptable.

**Q48.** When an organiser signs a member up for a full trip, does the member join the back of the waiting list like anyone else, or may the organiser put them on the trip over the limit?

**A.** They join the back of the waiting list like anyone else. First come, first served.

**Q49.** Should the log that organisers can read also record what members do themselves (signing up, dropping out, accepting a place), so that an organiser can settle an "I never dropped out" dispute either way?

**A.** I haven't thought about that. Your call.

**Q50.** Should a guest's name be shown to the other members going on the trip, or only to organisers and the member who brought them, with others just seeing for example "Mary O. + guest"?

**A.** I haven't thought about that. Your call.

**Q51.** In the last 24 hours, can an organiser accept a free place on behalf of a waiting member who phones in, under the same first-to-accept rule?

**A.** I haven't thought about that. Your call.

**Q52.** When a place offered to everyone waiting in the last 24 hours has been taken, should the others get an email saying it has gone, or do they only find out if they try to accept?

**A.** Yes. As soon as someone takes it, everyone else who was offered it gets an email saying it has gone. Anyone who tries to accept after that is told plainly that it's gone.

**Q53.** Once a trip has started, may an organiser still correct who was on it, for example adding someone who turned up or removing a no-show, so that the trip history is right?

**A.** I haven't thought about that. Your call.

**Q54.** When you move to a proper mail service, what should happen if it is down or an email is rejected or bounces: should we keep retrying for a while, and should organisers be told by email or is a list of failed emails they can look up enough?

**A.** The sign-up or whatever they did still goes through. A failed email is kept, and organisers can look up the failures at `GET /mail/failures`. That list is enough. Retrying is your call.

**Q55.** If the secretary makes a mistake in an email template, such as misspelling a placeholder for the trip title or date, should the email still go out using the built-in standard wording, with the problem reported for someone to fix?

**A.** I haven't thought about that. Your call.
