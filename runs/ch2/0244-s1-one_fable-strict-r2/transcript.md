# Questions put to the client, and the client's answers

**Q1.** When someone with a place drops out, should the first person on the waiting list get the place automatically (and be emailed), or should they be offered it and have to accept?

**A.** Automatically. The first person waiting gets the place and is emailed. It's fair, and it's no work for the organiser.

**Q2.** How long before the trip starts should the reminder email go out?

**A.** Two days before, at nine in the morning club time. Put both in the config as `reminder_days` and `reminder_hour`, because the committee will argue about them. Two days leaves time to fill a freed place.

**Q3.** Should reminders go only to people who have a place, or also to people still on the waiting list?

**A.** Only people with a place. It should tell them how to drop out.

**Q4.** Is there a cut-off for signing up or dropping out before a trip, or are both allowed right up to the start time?

**A.** No cut-off before the start. Once the trip has started, nobody can sign up.

**Q5.** If someone drops out very close to the trip, should the next person waiting still be moved into the place automatically, or is there a point after which that should stop (and if so, how long before the start)?

**A.** In the last 24 hours it stops being automatic. Everyone waiting is emailed and the first to accept gets it, with `POST /trips/{id}/accept`. Someone moved up an hour before may never see it, and the seat goes empty. Make the hours a setting, `late_window_hours`.

**Q6.** If an organiser reduces the number of places below the number of people already going, what should happen: refuse the change, keep everyone who already has a place, or move the latest sign-ups to the waiting list?

**A.** Keep everyone who already has a place. The trip is over-full and takes no more sign-ups, and the organiser sorts it out. The tool doesn't throw anyone off a trip by itself.

**Q7.** If people are to be moved back to the waiting list when places are reduced, should they go to the front of it, ahead of those already waiting?

**A.** Nobody gets moved back to the waiting list. Everyone going keeps their place.

**Q8.** If an organiser increases the number of places, should people on the waiting list be moved in automatically, in order, and emailed?

**A.** Yes. They move up in order by the normal rules, and each one is emailed.

**Q9.** When an organiser changes a trip's start time, who should be emailed: only those going, or those waiting too?

**A.** I haven't thought about that. Your call.

**Q10.** If a trip's date is moved after the reminder has already gone out, should a new reminder be sent for the new date?

**A.** I haven't thought about that. Your call.

**Q11.** If someone gets a place after the normal reminder time has passed, should they get a reminder straight away, or is the email confirming their place enough?

**A.** Send them the reminder straight away, just the once.

**Q12.** When a trip is cancelled, should both the people going and the people waiting be emailed?

**A.** Yes, everyone signed up or waiting gets an email. A trip that just vanishes makes people phone.

**Q13.** Should a cancelled trip still appear in the trip list, marked as cancelled, or disappear from it?

**A.** It stays in the list, marked cancelled with `cancelled: true`. If it disappears, people phone.

**Q14.** Can a cancelled trip ever be brought back, or is cancelling final?

**A.** I haven't thought about that. Your call.

**Q15.** When an organiser removes a member from the club, should they lose their places on all upcoming trips, with the next person waiting moved in each time?

**A.** Yes. Their places on future trips are freed and go to whoever is waiting by the normal rules.

**Q16.** When a member is removed, should their personal details (name, phone, email) be erased completely, or kept for past trip records?

**A.** Kept. They're switched off, not deleted, so past trips still show them. The club wants its trip history.

**Q17.** Should a removed member be emailed to say they have been removed?

**A.** No, they get no email.

**Q18.** Should a removed member be logged out immediately, and be able to be added again later with the same email address as a fresh member?

**A.** Yes, once removed they can't log in. I haven't thought about adding them back later. Your call.

**Q19.** How long should an emailed login link stay valid?

**A.** Seven days. Members open their mail days late.

**Q20.** Should each login link work only once?

**A.** No, it should work more than once. They click twice, and nothing here is worth stealing.

**Q21.** How long should someone stay logged in before needing a new link?

**A.** Ninety days.

**Q22.** If someone asks for a login link with an email address that isn't a member's, should the reply look the same as normal (so outsiders can't find out who is a member), with no email sent?

**A.** Yes. Same reply either way, and no email goes out. Otherwise anyone could find out who's in the club.

**Q23.** May ordinary members see who else is going on a trip, or only the number of places taken?

**A.** A member with a place sees the others going as first name and initial, like "Mary O.", in a `going` list. A member without a place sees only how many are going. Phone numbers and full names are for organisers only.

**Q24.** Should ordinary members be able to see from the trip details whether they themselves are going or waiting, and their position in the waiting list?

**A.** Yes. Give them a `me` field with their status (going, waiting, offered or none) and their `position` when waiting. They don't see how long the list is or who's on it.

**Q25.** Should members get an email confirming their own actions (signing up, joining the waiting list, dropping out), or only when something changes that they didn't do themselves?

**A.** I haven't thought about that. Your call.

**Q26.** Should people be emailed when a trip's title changes, or only when the date or time changes?

**A.** I haven't thought about that. Your call.

**Q27.** Should people on the waiting list be emailed each time their position moves up, or only when they get a place?

**A.** I haven't thought about that. Your call.

**Q28.** If someone drops out and then signs up again, should they go to the back of the queue like anyone else?

**A.** Yes, they go to the back.

**Q29.** Can organisers sign up for trips themselves, and do they take up a place like any other member?

**A.** I haven't thought about that. Your call.

**Q30.** Do organisers need to be able to add or remove another person on a trip on their behalf, for example someone who phones in?

**A.** Yes. Some members phone. An organiser can sign them up or drop them out by sending `member_id`, and the member is emailed.

**Q31.** Should organisers be emailed about anything, such as someone dropping out close to the trip?

**A.** I haven't thought about that. Your call.

**Q32.** Can any organiser edit or cancel any trip and add or remove members, including making other people organisers?

**A.** Any organiser can do anything on any trip. I haven't thought about who can make other people organisers. Your call.

**Q33.** Should it be impossible to remove the last remaining organiser, so the club can't be locked out?

**A.** I haven't thought about that. Your call.

**Q34.** Should trips that have already started still show in the trip list, or only upcoming ones?

**A.** Only upcoming ones, soonest first. Past trips are left out unless someone asks for them.

**Q35.** Should organisers be prevented from changing or cancelling a trip that has already started?

**A.** I haven't thought about that. Your call.

**Q36.** Can a member be signed up for two trips that take place at the same time?

**A.** I haven't thought about that. Your call.

**Q37.** Which time zone should dates and times in emails be shown in (for example UK time)?

**A.** The club's own time zone, set once as `timezone` in the config, with `Europe/London` if it isn't set. Everyone is in one place, so 9:00 must mean 9:00.

**Q38.** Should new members get a welcome email when an organiser adds them?

**A.** I haven't thought about that. Your call.

**Q39.** Is there any personal data you need deleted after a certain time, such as who went on old trips?

**A.** I haven't thought about that. Your call.

**Q40.** Is there any specific wording, club name or contact detail that should appear in the emails?

**A.** The wording of every email should be in files under `templates/`, one per kind of mail, so the secretary can reword them without touching code. Ask me about specifics.

**Q41.** In the last 24 hours, if a place is free and people are waiting, can a member who isn't on the waiting list sign up and take it directly, or must they join the waiting list and compete for it with `accept` like the others?

**A.** I haven't thought about that. Your call.

**Q42.** If an organiser adds places during the last 24 hours, should those also be offered to everyone waiting (first to accept gets it), rather than filled automatically in order?

**A.** Yes, same rule. Inside the last 24 hours a free place is offered to everyone waiting and the first to `accept` gets it, because someone moved up at the last minute may never see it.

**Q43.** When an organiser signs someone up for a full trip on their behalf, does that person join the back of the waiting list like anyone else, or can the organiser put them straight in, over the limit?

**A.** They join the back of the waiting list like anyone else. The organiser is just doing it for them, not jumping the queue.

**Q44.** If someone signs up directly for a trip with free places after the reminder time has already passed (say, the day before), should they also get the reminder straight away?

**A.** Yes. Anyone who gets a place after the reminder time gets the reminder straight away, just the once.

**Q45.** Can someone drop out, or be dropped out by an organiser, after the trip has started, or is the list of who went frozen at the start?

**A.** No, once the trip has started it's too late. The drop-out is refused with a plain message saying the trip has started, and the record still shows them as going. Money and reservations are the organiser's business, not the tool's.

**Q46.** When a late place is offered to everyone waiting and one person accepts it, should the others be emailed that it has gone, or only be told if they try to accept?

**A.** Email them. As soon as the place is taken, everyone else who was offered it gets a mail saying it has gone.

**Q47.** The reminder must tell people how to drop out: what should it say, for example use the website, reply to the email, or phone someone (and if so, what number)?

**A.** I haven't thought about that. Your call.

**Q48.** What club name, sign-off and contact details should appear in the emails?

**A.** The mail should come from a person, not a no-reply address, and replies go to the trip's contacts through `reply_to`. They reply to emails, so a person has to get them. Ask me about specifics.

**Q49.** Is there anything every reminder should say besides the trip title, the date and time, and how to drop out, such as what to bring or who to call on the day?

**A.** I haven't thought about that. Your call.

**Q50.** Do trips need any details beyond title, start time and number of places, such as a meeting point or description, to be shown to members and included in emails?

**A.** I haven't thought about that. Your call.

**Q51.** Who may look at past trips and who went on them: only organisers, or ordinary members too?

**A.** I haven't thought about that. Your call.

**Q52.** Should all members be emailed when a new trip is set up, or will you announce trips yourselves?

**A.** I haven't thought about that. Your call.

**Q53.** When a member's phone number, name or email address changes, who should be able to update it: the member, organisers only, or both?

**A.** I haven't thought about that. Your call.

**Q54.** Should organisers be able to see a list of all members with their contact details, including those who have been removed?

**A.** I haven't thought about that. Your call.
