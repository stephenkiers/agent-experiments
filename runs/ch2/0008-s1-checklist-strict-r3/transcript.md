# Questions put to the client, and the client's answers

**Q1.** When a place frees up on a full trip, should the first person on the waiting list be moved in automatically and emailed, or offered the place and given a time limit to accept it?

**A.** Move them in automatically and email them. It's fair and it's no work for the organiser.

**Q2.** If places are moved up automatically, is there a cut-off before the start (say 24 hours) after which nobody is promoted, because they may not see the email in time?

**A.** Yes, 24 hours. Inside that window nobody is moved up. Everyone waiting gets an email and the first to accept with `POST /trips/{id}/accept` gets the place, because someone moved up an hour before may never see it and the seat goes empty. The hours are a setting, `late_window_hours` in `config.json`.

**Q3.** Is there a deadline after which members can no longer drop out themselves, and if so how long before the trip and what should they do instead?

**A.** I haven't thought about that. Your call.

**Q4.** Until when can members sign up: right up to the start time, or do sign-ups close earlier?

**A.** Right up to the start time. Once the trip has started, nobody can sign up.

**Q5.** How long before a trip should the reminder be sent (for example 48 hours)?

**A.** Two days before, at 09:00 club time. That gives time to fill a freed place before the 24-hour rule starts. Put them in the config as `reminder_days` and `reminder_hour`.

**Q6.** Should people on the waiting list get any reminder, or only those with a place?

**A.** Only those with a place. The reminder is about going and tells them how to drop out.

**Q7.** If someone gets a place after the reminder time has already passed, should they get a reminder straight away?

**A.** Yes, send it to them straight away, once.

**Q8.** When an organiser reduces the places below the number already going, should the latest sign-ups be moved to the front of the waiting list, or should the change be refused or everyone keep their place?

**A.** Everyone keeps their place. The trip is over-full and takes no more sign-ups, and the organiser sorts it out. The tool doesn't throw anyone off a trip by itself.

**Q9.** Which changes to a trip should email the people signed up: date or time, title, number of places, cancellation?

**A.** A cancellation emails everyone signed up or waiting, and the trip stays in the list marked `cancelled: true`, because a trip that vanishes makes people phone. I haven't thought about the other changes. Your call.

**Q10.** If a trip's date changes, should everyone keep their place and waiting position, or must they confirm again?

**A.** I haven't thought about that. Your call.

**Q11.** Should organisers be able to add or remove a particular member on a trip (for someone who phones in), including going over the limit or jumping the waiting list?

**A.** Yes, an organiser can sign a member up or drop them out on their behalf, and the member is emailed, because some members phone. The organiser's call carries `member_id`. I haven't thought about going over the limit or jumping the list. Your call.

**Q12.** Should organisers be emailed when someone drops out, especially close to the trip, or is checking the list enough?

**A.** I haven't thought about that. Your call.

**Q13.** Can ordinary members see who else is going, and if so just names, or nothing beyond the number of places taken?

**A.** A member with a place sees the others going as first name and initial, like `{"name": "Mary O."}` in the `going` list. A member without a place sees only how many are going. Full names and phone numbers are for organisers only, because phone numbers must not get around.

**Q14.** Should every organiser be able to manage every trip and member, or should a trip only be editable by its own leader?

**A.** Any organiser can do anything on any trip. There are only six of them and they cover for each other.

**Q15.** Can only people an organiser has added to the membership log in, with no self-registration?

**A.** Yes. Only people an organiser has added can log in or sign up. The club knows its members, and open sign-up invites strangers on to trips.

**Q16.** When a member is removed, should they be logged out, taken off all future trips (promoting waiting people) and have their personal details deleted?

**A.** They're switched off, not deleted, so they can't log in. Their places on future trips are freed and passed on to whoever's waiting. Past trips still show them, because the club wants its trip history.

**Q17.** How long should a login link stay valid, and should it work only once?

**A.** Seven days, and it can be used more than once. Members open mail days late and click twice, and nothing here is worth stealing.

**Q18.** How long should a member stay logged in before needing a new link (for example 30 days)?

**A.** 90 days. Anything shorter and they'll be phoning the organiser.

**Q19.** Do any members share an email address, such as couples or families?

**A.** Every member has their own address. A second member with the same address is refused, and addresses are compared ignoring case and spaces.

**Q20.** Can a member bring a guest or sign up someone else, such as a partner or child?

**A.** One guest per trip, named, and the guest takes a place. Partners come along, but more than one crowds members out. The sign-up can carry `guest_name`.

**Q21.** Is there any limit on how many trips a member can sign up or wait for, including two trips on the same day?

**A.** I haven't thought about that. Your call.

**Q22.** Does signing up need anything extra, such as an emergency contact, medical notes, a car-share offer or agreement to terms?

**A.** I haven't thought about that. Your call.

**Q23.** Does the club charge for trips or need to record payment or attendance, now or in the near future?

**A.** I haven't thought about that. Your call.

**Q24.** How long should past trips and their attendance lists be kept, and should members still see them?

**A.** I haven't thought about that. Your call.

**Q25.** Should a new member receive a welcome email when an organiser adds them?

**A.** I haven't thought about that. Your call.

**Q26.** What time zone is the club in, so that emails show trip times in local time?

**A.** It's set once in `config.json` as `timezone`, and every time sent or shown uses it. Everyone's in one place, so 9:00 must mean 9:00.

**Q27.** Besides title, start time and places, will trips need details such as meeting point, difficulty or description soon?

**A.** I haven't thought about that. Your call.

**Q28.** Will your existing member list need importing, and roughly in what format?

**A.** I haven't thought about that. Your call.

**Q29.** If a member signs up with a guest and only one place is free (or only one frees up for them at the top of the waiting list), should they both wait for two places, with people behind them able to take the single one, or should the member go and the guest wait?

**A.** They wait together for two places, and someone behind them who needs only one place goes ahead and takes the single seat. The pair stays first in line. An empty seat is worse than a skipped turn.

**Q30.** Inside the 24-hour window, if a place is free while people are still waiting, can someone who isn't on the waiting list take it by signing up, or is it reserved for those waiting to accept?

**A.** I haven't thought about that. Your call.

**Q31.** Can a member who has already signed up add, rename or remove their guest later, without losing their own place or queue position?

**A.** I haven't thought about that. Your call.

**Q32.** When members with a place see who's going, should they also see guests (for example "Tom B." or just "guest of Mary O."), or should guests be visible only to organisers?

**A.** I haven't thought about that. Your call.

**Q33.** If someone who was switched off rejoins the club, should an organiser adding the same email address again reactivate their old record?

**A.** I haven't thought about that. Your call.
