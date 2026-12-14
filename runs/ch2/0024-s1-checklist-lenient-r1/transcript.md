# Questions put to the client, and the client's answers

**Q1.** When a place frees up on a full trip, should the first person waiting get it automatically (and be emailed), or be offered it and have to accept within a time limit?

**A.** Automatically. The first person waiting gets the place and is emailed, because it's fair and it's no work for the organiser.

**Q2.** If places free up close to the trip (say the night before), should waiting people still be moved up automatically, and is there a cut-off after which this stops?

**A.** No. In the last 24 hours nobody is moved up automatically: everyone waiting is emailed and the first to accept gets it, because someone moved up an hour before may never see it. Accepting is `POST /trips/{id}/accept`, and the 24 hours is a setting, `late_window_hours`.

**Q3.** Can members drop out at any time before the trip starts, or is there a deadline after which they must contact an organiser (or are flagged as a late drop-out)?

**A.** Any time before the trip starts, with no deadline and no late flag. Dropping out just frees the place.

**Q4.** When do sign-ups close: at the trip's start time, some hours before, or on a date the organiser sets per trip?

**A.** At the start time. Nobody can sign up for a trip that has started.

**Q5.** How long before a trip should the reminder go out, and should it be the same for every trip?

**A.** Two days before, at 09:00 club time, and the same for every trip. That gives time to fill a freed place before the last 24 hours. Both numbers go in the config as `reminder_days` and `reminder_hour`, because the committee will argue about them.

**Q6.** Should people on the waiting list also get a reminder, or only those with a place?

**A.** Only those with a place. It should also tell them how to drop out.

**Q7.** If someone gets a place after the reminder time has already passed, should they get a reminder straight away or none?

**A.** Straight away, once.

**Q8.** If an organiser reduces the number of places below the number already going, should the latest sign-ups be moved to the top of the waiting list, should everyone keep their place (trip over-full), or should the change be refused?

**A.** Everyone keeps their place and the trip is over-full. It takes no more sign-ups, and the organiser sorts it out, because the tool doesn't throw anyone off a trip by itself.

**Q9.** When an organiser changes a trip, which changes should email people (date/time, title, places), and should waiting people be told as well as those going?

**A.** I haven't thought about that. Your call.

**Q10.** If an organiser moves a trip to a new date, should everyone stay signed up and get a fresh reminder for the new date?

**A.** I haven't thought about that. Your call.

**Q11.** When an organiser removes a member, should they be dropped from all future trips (moving waiting people up), and should they be emailed about it?

**A.** Yes. They're switched off, not deleted, and their places on future trips are freed and passed on by the usual rules. Past trips still show them, because we want the history. They don't get an email.

**Q12.** Should ordinary members be able to see who else is going on a trip (names only, never phone numbers), or only the counts plus their own status?

**A.** A member who has a place sees the others going as first name and initial, like "Mary O.", in a `going` list. A member without a place sees only how many are going. Phone numbers must not get around.

**Q13.** Can organisers sign a member up or remove them from a trip on their behalf, for example for someone who phones in?

**A.** Yes. Some members phone in. The organiser's sign-up or drop-out carries a `member_id`, and the member is emailed.

**Q14.** Can an organiser override the limit or the waiting-list order, for example to guarantee a leader a place or add one extra person?

**A.** I haven't thought about that. Your call.

**Q15.** Are all organisers equal, able to manage every trip and every member (including adding or removing other organisers), provided the last organiser can never be removed?

**A.** Yes, any organiser can do anything on any trip. I haven't thought about adding or removing other organisers. Your call.

**Q16.** Should organisers be emailed when someone drops out or a place changes hands, and if so only close to the trip or every time?

**A.** I haven't thought about that. Your call.

**Q17.** How long should an emailed login link stay valid, assuming it works only once?

**A.** Seven days, and it shouldn't be single use. Half of them don't open the email till the weekend, and they click twice.

**Q18.** How long should a member stay logged in before needing a new link: days, weeks or months?

**A.** Ninety days.

**Q19.** Can two members share one email address (for example a couple), and if so how should they log in and be told apart?

**A.** No. Every member has their own address, and a second member with the same address is refused. Addresses are compared ignoring case and spaces.

**Q20.** Do members ever bring guests or sign up someone else, such as a partner or child, who takes up a place?

**A.** Yes, one guest per trip. The guest is named and takes a place, so the sign-up can carry a `guest_name`. Partners come along, but more than one would crowd members out.

**Q21.** Is there any limit on how many upcoming trips a member can be signed up or waiting for, including two on the same day?

**A.** I haven't thought about that. Your call.

**Q22.** Besides title, start time and places, do trips need details such as meeting point, description, difficulty or leader that should appear in emails?

**A.** I haven't thought about that. Your call.

**Q23.** Should reminders and emails show times in UK time (including summer time), or is the club in another time zone?

**A.** Everything is in the club's own time zone, set once in the config as `timezone`, which is Europe/London unless changed. Everyone is in one place, so "9:00" must mean 9:00.

**Q24.** When a trip is cancelled, should everyone going and waiting be emailed, and should organisers be able to include a reason?

**A.** Yes, everyone going and waiting is emailed. The trip stays in the list marked `cancelled: true`, because a trip that vanishes makes people phone. I haven't thought about a reason. Your call.

**Q25.** How long should past trips and removed members' personal details (name, phone, email) be kept before being deleted?

**A.** I haven't thought about that. Your call.

**Q26.** Do you already have a member list that needs importing, or will organisers add the roughly 200 members one at a time?

**A.** I haven't thought about that. Your call.

**Q27.** Should members be able to update their own name, phone number or email address, or must an organiser do it?

**A.** I haven't thought about that. Your call.

**Q28.** If a member with a guest reaches the front of the waiting list (or signs up) when only one place is free, should the pair wait until two are free while others behind them go ahead, hold up the queue, or be split so the member goes alone?

**A.** The pair waits until two places are free, and someone behind them who needs only one place goes ahead, though the pair stay first in line. An empty seat is worse than a skipped turn.

**Q29.** Can a member add or remove just their guest after signing up, and if adding a guest to a full trip, does the guest go to the back of the waiting list while the member keeps their place?

**A.** Adding a guest to a full trip is refused with a plain message, and their own booking stays as it was, because a guest never waits alone. Adding a guest later is just a second `POST /trips/{id}/signup` with `guest_name`. I haven't thought about removing just the guest. Your call.

**Q30.** In the last 24 hours, if a place is free but people are still waiting, can someone not on the waiting list sign up and take it, or is it only for those waiting?

**A.** I haven't thought about that. Your call.

**Q31.** When an organiser signs up a member who phoned in and the trip is full, should they join the waiting list like anyone else, or can the organiser choose to put them on the trip over the limit?

**A.** They join the waiting list like anyone else when the trip is full. I haven't thought about letting an organiser put someone on over the limit. Your call.

**Q32.** Should guests' names appear in the going list that other members with a place can see (as first name and initial), or only to organisers?

**A.** I haven't thought about that. Your call.

**Q33.** If a removed member rejoins and an organiser adds the same email address again, should their old record and history be switched back on?

**A.** I haven't thought about that. Your call.
