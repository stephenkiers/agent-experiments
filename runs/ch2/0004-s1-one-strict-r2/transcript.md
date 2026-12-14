# Questions put to the client, and the client's answers

**Q1.** When a place frees up on a full trip, should the first person waiting get it automatically (and be emailed), or be offered it and have to accept within a time limit (if so, how long)?

**A.** Automatically: the first person waiting gets the place and is emailed. It's fair and it's no work for the organiser.

**Q2.** Is there a cut-off for dropping out (e.g. 48 hours before the start), and if so what should happen to a member who needs to drop out after it?

**A.** I haven't thought about that. Your call.

**Q3.** Is there a cut-off for signing up or moving up from the waiting list before a trip (e.g. no automatic promotions in the last 24 hours)?

**A.** Yes. In the last 24 hours a freed place isn't given automatically; everyone waiting is emailed and the first to accept with `POST /trips/{id}/accept` gets it, because someone moved up an hour before may never see it. Put the hours in `config.json` as `late_window_hours`.

**Q4.** How long before a trip should the reminder go out, and should there be more than one?

**A.** One reminder, two days before, at 09:00 club time, and it should say how to drop out. Two days leaves time to fill a freed place before the 24-hour rule starts. Make those `reminder_days` and `reminder_hour` in `config.json`.

**Q5.** Should people on the waiting list get the reminder too, or only those with a place?

**A.** Only those with a place.

**Q6.** If someone signs up or is promoted after the reminder time has already passed, should they get a reminder straight away?

**A.** Yes, send it to them straight away, once.

**Q7.** If an organiser reduces the number of places below the number already going, what should happen: refuse the change, move the latest sign-ups to the front of the waiting list, or let everyone already going keep their place?

**A.** Let everyone already going keep their place. The trip is over-full, takes no more sign-ups, and the organiser sorts it out, because the tool doesn't throw anyone off a trip by itself.

**Q8.** If an organiser changes a trip's date or time, do members keep their places, and should a fresh reminder be sent for the new time?

**A.** I haven't thought about that. Your call.

**Q9.** Which trip changes should email people (title, start time, number of places, cancellation), and should those on the waiting list get them too?

**A.** A cancellation emails everyone signed up or waiting, and the trip stays in the list with `cancelled: true`, because a trip that vanishes makes people phone. The other changes I haven't thought about. Your call.

**Q10.** Should organisers get any emails, for example when someone drops out (especially at short notice)?

**A.** I haven't thought about that. Your call.

**Q11.** Can organisers add or remove a particular member on a trip themselves, or reorder the waiting list?

**A.** Yes, an organiser can sign a member up or drop them out on their behalf by putting `member_id` in the body, and the member is emailed, because some members phone. Reordering the waiting list I haven't thought about. Your call.

**Q12.** Are there limits on how many trips one member can be signed up or waiting for, including two trips on the same day?

**A.** I haven't thought about that. Your call.

**Q13.** If someone drops out and then signs up again, do they simply join the back of the queue like anyone else?

**A.** Yes, they go to the back.

**Q14.** When an organiser removes a member from the club, should they be dropped from all upcoming trips (promoting waiters), and should their name stay on past trips or be erased?

**A.** Switch them off, don't delete them. Their places on future trips are freed and passed on, and past trips still show them, because the club wants its trip history.

**Q15.** May ordinary members see who else is going (names only, or nothing beyond the number of places taken)?

**A.** A member who has a place sees the others going as first name and initial, like "Mary O.", in a `going` list. A member without a place sees only how many are going. Phone numbers mustn't get around.

**Q16.** Should organisers be able to see members' phone numbers for every trip, or only for trips they lead themselves?

**A.** Every trip. Any organiser can do anything on any trip.

**Q17.** Should members see past and cancelled trips in the trip list, or only upcoming ones?

**A.** Upcoming trips, soonest first, with past ones left out unless asked for. Cancelled trips stay in the list marked cancelled, because a trip that vanishes makes people phone.

**Q18.** Once a trip has started, should all sign-ups, drop-outs and edits be blocked?

**A.** Sign-ups and drop-outs, yes. A drop-out after the start is refused with a plain message that the trip has started, and they still show as going, since money and reservations are the organiser's business. Edits I haven't thought about. Your call.

**Q19.** How long should an emailed login link stay valid, and should it work only once?

**A.** Seven days, and it can be used more than once. Members open mail days late and click twice, and nothing here is worth stealing.

**Q20.** How long should a member stay logged in before needing a new link?

**A.** Ninety days.

**Q21.** Do you have an existing list of members to import, or will organisers add them one at a time?

**A.** Only organisers add members, with `POST /members`; nobody registers themselves, because the club knows its members. Whether to bulk-load a list I haven't thought about. Your call.

**Q22.** Can two members share one email address (e.g. a couple), or does each member have their own?

**A.** Each member has their own address. Compare addresses ignoring case and spaces, and refuse a second member with the same one.

**Q23.** Can members bring guests or sign up someone else, such as a partner?

**A.** A member may bring one guest per trip, named in `guest_name`, and the guest takes a place. Partners come along, but more than one crowds members out.

**Q24.** What time zone is "club time" (e.g. Europe/London), so reminders go out at the right hour, including across daylight-saving changes?

**A.** It's set once in `config.json` as `timezone`, an IANA name, and `Europe/London` if it's absent. Every time sent or shown uses that zone, because everyone is in one place and "9:00" must mean 9:00.

**Q25.** If a member wants to bring a guest but only one place is free, should they both wait, or should the member take the place and the guest wait separately?

**A.** They wait together as one booking, and the single place goes to the next person who fits. A guest never holds a place on their own.

**Q26.** If a waiting member with a guest is first in line and only one place frees up, should they be skipped for the next person who fits, keep their spot until two places are free, or be offered the one place alone?

**A.** Skip them for the next person who needs one place, but they keep their spot first in line until two places are free. An empty seat is worse than a skipped turn.

**Q27.** Can a member add or remove a guest after signing up without losing their own place or spot in the queue, and if adding a guest to a full trip, where does the guest go?

**A.** Adding a guest is a second `POST /trips/{id}/signup` with `guest_name`. If the trip is full it's refused with a plain message and their booking stays as it was, because a guest never waits on their own. Removing a guest I haven't thought about. Your call.

**Q28.** May organisers sign someone up when a trip is full, putting them over the limit, or do they join the waiting list like anyone else?

**A.** They join the waiting list like anyone else. The organiser is just acting for the member, and a trip never has more bookings than places.

**Q29.** In the last 24 hours, if a place is free and nobody has accepted it yet, can someone not on the waiting list sign up and take it directly, or is it held for those waiting?

**A.** I haven't thought about that. Your call.

**Q30.** In the other members' `going` list, how should a guest appear: by name in the same short form, as something like "Mary O.'s guest", or only in the count?

**A.** I haven't thought about that. Your call.

**Q31.** Should organisers be able to make another member an organiser or remove that role later, beyond setting it when the member is added?

**A.** I haven't thought about that. Your call.

**Q32.** If a member who was switched off needs to come back, should adding the same email again reactivate their old record and history?

**A.** I haven't thought about that. Your call.
