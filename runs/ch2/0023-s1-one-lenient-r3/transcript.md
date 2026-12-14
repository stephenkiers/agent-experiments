# Questions put to the client, and the client's answers

**Q1.** When a trip is full and someone drops out, should the first person waiting get the place automatically, or be offered it and have to accept within a time limit (and if so, how long)?

**A.** Automatically. The first person waiting gets the place and is emailed: it's fair, and it's no work for the organiser.

**Q2.** Is there a cut-off before the trip after which members can no longer drop out or sign up, or after which the waiting list stops moving up?

**A.** Nobody can sign up once a trip has started. In the last 24 hours the waiting list stops moving up by itself: everyone waiting is emailed and the first to accept gets it. Someone moved up an hour before may never see it. Make the hours a setting, `late_window_hours` in the config.

**Q3.** How long before a trip should the reminder be sent, and should there be just one?

**A.** Just one, two days before at 09:00 club time. That leaves time to fill a freed place before the last 24 hours start. Put them in the config as `reminder_days` and `reminder_hour`, because the committee will argue about them.

**Q4.** If someone gets a place (by signing up or moving up from the waiting list) after the reminder time has already passed, should they get a reminder straight away?

**A.** Yes, send it to them straight away, once.

**Q5.** Should people on the waiting list get a reminder too, or only those with a place?

**A.** Only those with a place.

**Q6.** Which changes to a trip should email people (date/time, title, number of places, cancellation), and should the waiting list be told as well as those going?

**A.** A cancellation emails everyone, both those going and those waiting. The trip stays in the list with `cancelled: true`, because a trip that vanishes makes people phone. I haven't thought about the other changes. Your call.

**Q7.** If an organiser reduces the places below the number already going, what should happen: refuse it, bump the latest sign-ups to the front of the waiting list, or let everyone keep their place?

**A.** Let everyone keep their place. The trip is over-full and takes no more sign-ups, and the organiser sorts it out. The tool doesn't throw anyone off a trip by itself.

**Q8.** If an organiser increases the places, should people on the waiting list move up automatically?

**A.** Yes. They move up by the normal rules and are emailed.

**Q9.** If a trip's date is changed, should people keep their places, and should the reminder be sent again for the new date even if one already went out?

**A.** I haven't thought about that. Your call.

**Q10.** Should members get a confirmation email for their own actions (signing up, joining the waiting list, dropping out), or only for changes made by others or by the system?

**A.** When an organiser signs them up or drops them out on their behalf, they're emailed. I haven't thought about confirmations for their own actions. Your call.

**Q11.** Should organisers be emailed about anything, such as a late drop-out?

**A.** I haven't thought about that. Your call.

**Q12.** When an organiser removes a member, should their places on upcoming trips be freed and offered to the waiting list, and should that member be emailed?

**A.** Yes, their places on future trips are freed and passed on to the waiting list in the usual way. The removed member gets no mail.

**Q13.** Should a removed member's name still appear in the records of past trips, or should their personal details be erased?

**A.** Keep them. A removed member is switched off, not deleted, and past trips still show them. The club wants its trip history.

**Q14.** Can organisers add someone to a trip or take them off it on their behalf, for example for members who phone instead of using email?

**A.** Yes, some members phone. The organiser's sign-up or drop-out carries `member_id`, and the member is emailed. A member can't do that for someone else.

**Q15.** Do any members share an email address (such as couples), and if so do they need separate accounts?

**A.** Every member has their own address. A second member with the same address is refused. Compare addresses ignoring case and spaces.

**Q16.** Can organisers sign up for trips themselves and take a place like any other member?

**A.** I haven't thought about that. Your call.

**Q17.** Can any organiser edit or cancel any trip and add or remove other organisers, or are some of these restricted to the trip's creator or the first organiser?

**A.** Any organiser can do anything on any trip. Each trip has a list of `contacts` chosen from the organisers. It starts as the one who made it, and any organiser can change it with `PATCH /trips/{id}`.

**Q18.** Should ordinary members be able to see who else is going on a trip, for instance names only, or nothing beyond the number of places taken?

**A.** A member with a place sees the others going as first name and initial, like "Mary O.". A member without a place sees only how many are going. Phone numbers and full names are for organisers only, so they don't get around.

**Q19.** Once a trip has started, should sign-ups, drop-outs and edits all be refused?

**A.** Sign-ups, yes, refused. Drop-outs too: tell them plainly the trip has started, and they still show as going. I haven't thought about edits. Your call.

**Q20.** Should cancelled and past trips still appear in the trip list?

**A.** Cancelled trips stay in the list, marked cancelled, so nobody phones wondering where it went. Past trips are left out unless asked for.

**Q21.** Can someone who dropped out sign up again, going to the back of the queue if the trip is full?

**A.** Yes, and they go to the back.

**Q22.** Are there limits on members, such as not booking two trips on the same day or a maximum number of upcoming trips?

**A.** I haven't thought about that. Your call.

**Q23.** Does sign-up for a trip open immediately when it is created, or at a set date, and should members be emailed when a new trip is posted?

**A.** I haven't thought about that. Your call.

**Q24.** How long should an emailed login link work, and how long should someone stay logged in before needing a new one?

**A.** The link works for 7 days and can be used more than once, and staying logged in lasts 90 days. Members open mail days late and click twice, and there's nothing here worth stealing.

**Q25.** What time zone should dates and times in emails be shown in (for example UK time with summer time)?

**A.** The club's own time zone, set once, so "9:00" means 9:00. That's `timezone` in the config, `Europe/London` if it isn't set, with times written as 24-hour HH:MM.

**Q26.** Do trips need other details, such as a meeting point, description or cost, shown to members and included in the reminder?

**A.** I haven't thought about that. Your call.

**Q27.** Do you need to bring in your existing 200 members in bulk, for example from a spreadsheet?

**A.** I haven't thought about that. Your call.

**Q28.** In the last 24 hours, if a place is free and people are waiting, can someone who isn't on the waiting list sign up and take it, or is it reserved for those waiting until one of them accepts?

**A.** I haven't thought about that. Your call.

**Q29.** What should the contacts on a trip be used for: who sees them (and which details, such as name, phone or email), and should they be emailed about anything, such as drop-outs?

**A.** Replies to any mail about the trip go to all its contacts, listed in the mail's `reply_to`, because people reply to emails and a person must get them. If no contacts are left, replies go to the club contact, `club_contact` in the config. I haven't thought about who sees the contacts' details or whether they're emailed about drop-outs. Your call.

**Q30.** Where should the config settings live (`late_window_hours`, `reminder_days`, `reminder_hour`, `timezone`): for example a `config.json` in the data folder, or somewhere else you expect to edit them?

**A.** In `DATA_DIR/config.json`, not in the code, because the committee will argue about the numbers. All the keys are optional and it's read at start.

**Q31.** If a removed member rejoins and an organiser adds the same email address again, should their old record be switched back on or should the request be refused?

**A.** I haven't thought about that. Your call.
