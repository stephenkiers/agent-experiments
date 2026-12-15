# Questions put to the client, and the client's answers

**Q1.** When a place frees up on a full trip, should the first person waiting be given the place automatically (and emailed), or should they be offered it and have to accept?

**A.** Given automatically to the first person waiting, and they're emailed. It's fair and it's no work for the organiser.

**Q2.** If places are offered rather than given automatically, how long does the person have to accept before it goes to the next person?

**A.** Places aren't normally offered one at a time. Only in the last 24 hours before a trip, everyone waiting is emailed and the first to accept gets it, with `POST /trips/{id}/accept`. There's no turn to wait for, so the seat isn't held up.

**Q3.** How long before a trip starts should the reminder go out (for example 24 hours, 2 days), and is it the same for every trip?

**A.** Two days before, at 09:00 club time. That leaves time to fill a freed place before the last 24 hours start. It's the same for every trip, set once in `config.json` as `reminder_days` and `reminder_hour`.

**Q4.** Who should get the reminder: only people with a place, or also people still on the waiting list (perhaps with different wording)?

**A.** Only people with a place. The waiting list doesn't get one.

**Q5.** Is there a cut-off before the start after which members can no longer sign up, or can they sign up right until the trip starts?

**A.** They can sign up right until the trip starts. After that it's refused.

**Q6.** Can members drop out right up to the start, or is there a deadline after which they must contact an organiser?

**A.** Yes, they can drop out right up to the start. No earlier deadline.

**Q7.** Should the waiting list stop moving people up at some point close to the start (for example the night before), so nobody is given a place too late to notice?

**A.** Yes. In the last 24 hours a freed place isn't given automatically. Everyone waiting is emailed and the first to accept gets it, because someone moved up an hour before may never see it. The hours are `late_window_hours` in the config.

**Q8.** If an organiser reduces the places below the number already going, what should happen: refuse the change, keep everyone and just let no one new in, or move the latest sign-ups to the waiting list?

**A.** Keep everyone. Nobody is removed. The trip is over-full, takes no more sign-ups, and the organiser sorts it out. The tool doesn't throw anyone off a trip by itself.

**Q9.** If people are moved from going to waiting because places were cut, should they go to the front of the waiting list, ahead of those already waiting?

**A.** Nobody is moved to waiting when places are cut. Everyone going stays going, and the organiser sorts it out.

**Q10.** If an organiser increases the places, should people waiting be moved up automatically straight away, in order?

**A.** Yes. They move up straight away by the normal rules, in order, and they're emailed.

**Q11.** When a trip's start time changes, should everyone going and waiting be emailed, and do they keep their places without having to reconfirm?

**A.** I haven't thought about that. Your call.

**Q12.** If a trip is moved to a new date after the reminder has already gone out, should a new reminder be sent for the new date?

**A.** I haven't thought about that. Your call.

**Q13.** If someone gets a place after the normal reminder time has passed, should they get a reminder straight away, or is the email telling them they have a place enough?

**A.** Send them the reminder straight away, once.

**Q14.** When a trip is cancelled, should both the people going and the people waiting be emailed?

**A.** Yes, both. Everyone signed up or waiting is emailed.

**Q15.** Should a cancelled trip still appear in the trip list (marked as cancelled), or disappear from it?

**A.** It stays in the list, marked cancelled, with `"cancelled": true`. A trip that vanishes makes people phone.

**Q16.** Can a cancelled trip ever be reinstated, or is cancelling final?

**A.** I haven't thought about that. Your call.

**Q17.** When an organiser removes a member from the club, should they automatically lose their places on upcoming trips, with those places going to the next people waiting?

**A.** Yes. Their places on future trips are freed and go to the next people waiting, by the usual rules.

**Q18.** When a member is removed, should their personal details (name, phone, email) be erased completely, or kept for the record of past trips?

**A.** Kept. They're switched off, not deleted, and past trips still show them. The club wants its trip history.

**Q19.** Should a removed member be emailed to say they have been removed, and be logged out immediately?

**A.** No email to them. They can't log in any more once they're switched off.

**Q20.** Can ordinary members see who else is going on a trip, or should names and phone numbers be visible only to organisers?

**A.** A member with a place sees the others going as first name and initial, like "Mary O.", in the `going` list. Full names and phone numbers are for organisers only. Phone numbers must not get around.

**Q21.** Should a member see their own status on a trip (going, or waiting and at what position) when they look at the trips?

**A.** Yes. They see their own state in `me`: going, waiting with their own `position`, offered, or none. They don't see how long the waiting list is or who's on it.

**Q22.** How long should an emailed login link work for, and should it work only once?

**A.** Seven days, and it can be used more than once. Members open mail days late and click twice, and nothing here is worth stealing.

**Q23.** How long should someone stay logged in before they need a new link?

**A.** Ninety days.

**Q24.** If someone asks for a login link with an email address that isn't a member's, should the reply look the same as normal (so it doesn't reveal who is a member) with no email sent?

**A.** Yes, exactly the same reply, and no email sent. Otherwise anyone can find out who's in the club.

**Q25.** Can organisers also sign up for trips as participants, taking up a place like any member?

**A.** I haven't thought about that. Your call.

**Q26.** Can any organiser change or cancel any trip and see its list, or only the organiser who created it?

**A.** Any organiser can do anything on any trip. Each trip also has `contacts`, a list of organisers that starts with whoever made it, and replies go to them.

**Q27.** Should a member get a confirmation email when they themselves sign up, join the waiting list or drop out, or only when something changes that they didn't do themselves?

**A.** I haven't thought about that. Your call.

**Q28.** Should people be emailed when only the title or the number of places changes, or only when the date or time changes?

**A.** I haven't thought about that. Your call.

**Q29.** Should organisers be emailed about anything, such as someone dropping out shortly before a trip?

**A.** I haven't thought about that. Your call.

**Q30.** If someone with a place drops out and signs up again, do they go to the back of the waiting list like anyone else?

**A.** Yes. They count as a new sign-up and go to the back, like anyone else. First come, first served.

**Q31.** Can a member be signed up for two trips that take place on the same day, or should that be prevented?

**A.** I haven't thought about that. Your call.

**Q32.** Should organisers be able to add or remove a particular person on a trip themselves, for example for a member who phones in?

**A.** Yes. An organiser can sign a member up or drop them out on their behalf, by putting `member_id` in the body, and the member is emailed. Some members phone.

**Q33.** Should past trips stay visible in the trip list for everyone, only for organisers, or not at all?

**A.** Past trips are left out of the list unless someone asks for them.

**Q34.** Should an organiser be able to create a trip with a start time in the past, or change a trip that has already started, or should both be refused?

**A.** I haven't thought about that. Your call.

**Q35.** Should a new member get a welcome email when an organiser adds them?

**A.** I haven't thought about that. Your call.

**Q36.** Should it be possible to remove an organiser, including the first one, and must there always be at least one organiser left?

**A.** I haven't thought about that. Your call.

**Q37.** Do members or organisers need to be able to correct a name, phone number or email address after a member has been added?

**A.** I haven't thought about that. Your call.

**Q38.** What time zone should dates and times in the emails be shown in (for example UK time)?

**A.** The club's own time zone, set once as `timezone` in the config, `Europe/London` if it's not set. Everyone's in one place, so 9:00 must mean 9:00.

**Q39.** How long should the records of past trips and who went on them be kept before being deleted, if at all?

**A.** I haven't thought about that. Your call.

**Q40.** Is there anything else you want to record for each trip that organisers currently rely on, such as a meeting point, a description or an emergency contact?

**A.** I haven't thought about that. Your call.

**Q41.** In the last 24 hours, if a freed place has been offered to everyone waiting but nobody has accepted yet, and someone not on the list signs up, do they get the place or must they join the waiting list?

**A.** I haven't thought about that. Your call.

**Q42.** If a trip is postponed while a last-24-hours place is still open to whoever accepts first, so that the trip is now more than 24 hours away, should that place go automatically to the first person waiting?

**A.** I haven't thought about that. Your call.

**Q43.** When an organiser signs a member up for a full trip, does that person join the back of the waiting list like anyone else, or can the organiser give them a place ahead of the list or above the limit?

**A.** They join the waiting list like anyone else and get a position. First come, first served.

**Q44.** In the last 24 hours, can an organiser accept a freed place on behalf of a waiting member who phones in?

**A.** I haven't thought about that. Your call.

**Q45.** You said replies go to a trip's contacts. Should each email about a trip show the contacts' names and email addresses in its text, so that people know who to write to?

**A.** I haven't thought about that. Your call.

**Q46.** Can ordinary members see a trip's contacts, and if so, what should they see: full name, email address, phone number, or only some of these?

**A.** I haven't thought about that. Your call.

**Q47.** Who can change a trip's contacts after it is set up, and must there always be at least one?

**A.** Any organiser can change them, with `PATCH /trips/{id}` setting `contacts`. There doesn't have to be one: if none is left, replies go to the club contact in the config, `club_contact`.

**Q48.** When someone accepts a last-24-hours place, should the others who were offered it be emailed that it has gone, or only be told if they try to accept?

**A.** Yes. As soon as the place is taken, everyone else who was offered it is emailed that it has gone. Nobody should be left thinking it's still open.

**Q49.** If a second place frees up in the last 24 hours while an earlier one is still unclaimed, should everyone waiting be emailed again?

**A.** I haven't thought about that. Your call.

**Q50.** Do any members share an email address, such as a couple, or can we insist that every member has their own?

**A.** Every member has their own address. Compare addresses ignoring case and spaces, and refuse a second member with the same one.

**Q51.** If a removed member rejoins with the same email address, should their old record and trip history be switched back on, or should they start as a new member?

**A.** I haven't thought about that. Your call.

**Q52.** Can an organiser correct who was on a trip after it has started, for example to remove someone who didn't turn up, or is the list fixed from the start time?

**A.** I haven't thought about that. Your call.

**Q53.** Can ordinary members ask to see past trips, and if so, all of them or only the ones they went on?

**A.** I haven't thought about that. Your call.

**Q54.** Should people still on the waiting list when a trip starts be emailed to say they didn't get a place?

**A.** I haven't thought about that. Your call.

**Q55.** Should all members be emailed when a new trip is added, or will you announce trips yourselves?

**A.** I haven't thought about that. Your call.
