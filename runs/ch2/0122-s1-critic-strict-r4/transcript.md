# Questions put to the client, and the client's answers

**Q1.** When a place frees up on a full trip, should the first person waiting get it automatically (and be emailed), or be offered it and have to accept within some time limit?

**A.** Automatically. The first person waiting gets the place and is emailed. It's fair and it's no work for the organiser.

**Q2.** Is there a cutoff before a trip after which members can't drop out or sign up, or after which the waiting list no longer moves up (and if so, how long before the start)?

**A.** Nobody can sign up once the trip has started, and dropping out after the start is refused with a plain message. In the last 24 hours nobody is moved up automatically: everyone waiting is emailed and the first to accept gets it, because someone moved up an hour before may never see it. Keep the 24 as `late_window_hours` in the config.

**Q3.** Do any members share an email address (couples or households, for example), and if so, how should each of them log in, sign up and receive emails?

**A.** Every member has their own address. Compare addresses ignoring case and spaces, and refuse a second member with the same address.

**Q4.** Can members bring guests or book a place for someone else, such as a partner or non-member, and if so, how should those places count towards the limit and be queued?

**A.** A member may bring one named guest per trip, and the guest takes a place, so the booking counts as two. Send it as `guest_name` on the sign-up. Partners come along, but more than one guest crowds members out.

**Q5.** When an organiser adds places to a full trip, should people on the waiting list move up in order straight away, under the same rules as after a drop-out?

**A.** Yes. They move up by the normal rules, and each one is emailed.

**Q6.** If someone drops out and later signs up again for the same trip, do they go to the back of the queue, or is there any case (such as dropping out by mistake) where they get their old place back?

**A.** They go to the back. I haven't thought about any exception for mistakes.

**Q7.** Should anyone get priority for places (for example leaders, first-timers or people who missed out last time), or is it strictly first come, first served?

**A.** Strictly first come, first served. It has to be fair and plain to see.

**Q8.** Do sign-ups open as soon as a trip is created, or do you need a set opening time or a draft stage, so trips can be checked first and everyone gets a fair chance?

**A.** I haven't thought about that. Your call.

**Q9.** If an organiser reduces the number of places below the number already going, should the change be refused, or should the latest sign-ups be moved to the front of the waiting list (or something else)?

**A.** Neither. Nobody is removed. The trip is over-full and takes no more sign-ups until it's back under the limit, and the organiser sorts it out, because the tool doesn't throw anyone off a trip by itself.

**Q10.** Are there members without email or who aren't comfortable online, and if so, how should they be booked on trips and told about changes?

**A.** Some members phone, so an organiser can sign a member up or drop them out on their behalf by passing `member_id`, and the member is emailed. Members with no email at all I haven't thought about. Your call.

**Q11.** Can organisers add or remove a particular member on a trip themselves, for example for someone who phones in?

**A.** Yes. An organiser can sign a member up or drop them out for them by sending `member_id`, and the member is emailed. Some members phone.

**Q12.** Can organisers put someone on a trip beyond the limit or jump them up the waiting list?

**A.** I haven't thought about that. Your call.

**Q13.** Do any trips involve payment, deposits or member conditions (such as experience level or paid-up subscription) that affect who can sign up?

**A.** Money and reservations are the trip organiser's business, not the tool's. I haven't thought about conditions like experience level or subscriptions. Your call.

**Q14.** Are there upcoming trips with existing sign-ups and waiting lists (in a spreadsheet, say) that must be carried over, keeping the current order?

**A.** I haven't thought about that. Your call.

**Q15.** How will the existing 200 members be loaded: is adding them one at a time enough, or do you need a bulk import?

**A.** I haven't thought about that. Your call.

**Q16.** Which changes to a trip should email people (date/time, title, number of places, cancellation), and should waiting-list members get those emails too?

**A.** When a trip is cancelled, everyone signed up or waiting is emailed, and the trip stays in the list marked `cancelled: true`. A trip that vanishes makes people phone. Ask me about specifics.

**Q17.** If a trip's date changes, should everyone keep their place and waiting-list position, or should they have to confirm they can still come?

**A.** I haven't thought about that. Your call.

**Q18.** Can a cancelled trip be reinstated with its previous sign-ups and waiting list, or would an organiser create a new one?

**A.** I haven't thought about that. Your call.

**Q19.** Do organisers need to send their own message to everyone on a trip, such as a change of meeting point or a weather warning, and should it reach the waiting list too?

**A.** I haven't thought about that. Your call.

**Q20.** How long before a trip should the reminder be sent?

**A.** Two days before, at 09:00 club time, and only to people with a place. Two days gives time to fill a freed place before the 24-hour rule starts. Make it `reminder_days` and `reminder_hour` in the config.

**Q21.** What should reminder and other trip emails contain besides title and start time, such as a contact name and phone number for late problems, and are leaders happy for that to be shared?

**A.** Plain text, and replies go to the trip's organisers by name, never a no-reply address, since they reply to emails. Put the trip's contacts in `reply_to`. I haven't thought about putting phone numbers in. Your call.

**Q22.** Should members be emailed when a new trip is opened for sign-up, and if so, all members or only those who have opted in?

**A.** I haven't thought about that. Your call.

**Q23.** Should ordinary members see who else is going or waiting (names only, or nothing), given that phone numbers are personal?

**A.** A member who has a place sees the others going as first name and initial, like "Mary O." A member without a place sees only how many are going, and members don't see who is waiting. Phone numbers and full names are for organisers only, because phone numbers must not get around.

**Q24.** When a member is removed, should their name, phone number and trip history be erased, or kept for the club's records (and for how long)?

**A.** Kept. They're switched off, not deleted, and past trips still show them, because the club wants its trip history. I haven't thought about how long to keep it. Your call.

**Q25.** When a member is removed from the club, should they be taken off all upcoming trips (promoting waiters), and should they receive any email about it?

**A.** Yes. Their places on future trips are freed and passed on to people waiting by the normal rules. The removed member gets no email.

**Q26.** Should it be impossible to remove or demote the last remaining organiser, including an organiser removing themselves, so the club can't be locked out?

**A.** I haven't thought about that. Your call.

**Q27.** Are all organisers equal (able to add members, make other organisers and edit any trip), or does each trip have its own leader with special rights?

**A.** All equal. Any organiser can do anything on any trip. Each trip has a list of contacts chosen from the organisers, called `contacts` and set with `PATCH /trips/{id}`. It starts with whoever made the trip.

**Q28.** Should a login link only ever go to an address an organiser has added, and if someone else asks for one, should they receive nothing or be told how to join or whom to contact?

**A.** Only to addresses an organiser has added. Give the same reply whether or not the address belongs to a member, and send nothing to a stranger. Otherwise anyone can find out who's in the club.

**Q29.** Do organisers need a history of who signed up, dropped out or was moved up, and when, for example to settle a dispute about a place?

**A.** Yes, for anything an organiser does for someone else or to a trip. Record who did it and when, and let organisers read it at `GET /log`. When a member says "I never dropped out", someone has to be able to check.

**Q30.** Should organisers get the list of who's coming, with phone numbers, by email before each trip, in case they have no access to the system on the day?

**A.** I haven't thought about that. Your call.

**Q31.** Do organisers need anything more than name and phone for people on a trip, such as an emergency contact or medical notes, and if so, who may see it?

**A.** I haven't thought about that. Your call.

**Q32.** Are any trips longer than one day, so that they need an end date as well as a start?

**A.** I haven't thought about that. Your call.

**Q33.** Are there trip details beyond title, start time and places that members need, such as meeting point, description or cost?

**A.** I haven't thought about that. Your call.

**Q34.** Do you need to record who actually turned up, and should no-shows or repeated late drop-outs have any consequence?

**A.** I haven't thought about that. Your call.

**Q35.** When cancelling or changing a trip, should organisers be able to add a reason or note that is included in the email?

**A.** I haven't thought about that. Your call.

**Q36.** Can a member be on two trips that overlap or fall on the same day, and is there any limit on how many upcoming trips one person can book?

**A.** I haven't thought about that. Your call.

**Q37.** Do you need to change a member's details or organiser status after they're added, including members changing their own phone or email?

**A.** I haven't thought about that. Your call.

**Q38.** Should new members get a welcome email when they are added, or hear nothing until they ask for a login link or join a trip?

**A.** I haven't thought about that. Your call.

**Q39.** Does any trip need a minimum number of people to go ahead, with a warning to the organiser or a cancellation if it isn't reached?

**A.** I haven't thought about that. Your call.

**Q40.** Do you run regular repeating walks that organisers would want to create in one go or copy from an earlier trip?

**A.** I haven't thought about that. Your call.

**Q41.** If only one place is free and the first person waiting has a guest (needs two), should the next person who fits go ahead of them, should everyone behind wait until two are free, or should they be offered the place without the guest?

**A.** The next person who fits goes ahead. The pair stays first in line and moves up when two places are free, because an empty seat is worse than a skipped turn.

**Q42.** In the last 24 hours, while a freed place is being offered to the waiting list, is it reserved for people already waiting or can any member who signs up take it, and if nobody waiting accepts, does it then open to anyone?

**A.** If nobody waiting accepts, the offer stays open until the trip starts, and the organisers are emailed if the place is still empty a set number of hours before. Make that `empty_place_alert_hours`, 6 unless changed. Whether a brand-new sign-up can take it in that window I haven't thought about. Your call.

**Q43.** If a member signs up with a guest and only one place is left, should both go on the waiting list, or should the member take the place and the guest wait?

**A.** Both go on the waiting list together. The member and their guest are one booking, and a guest never holds a place or waits on their own.

**Q44.** Can a member add, remove or rename their guest after signing up while keeping their own place or queue position, and if adding a guest to a full trip, what should happen?

**A.** Adding a guest on a full trip is refused with a plain message, and the booking stays as it was. A guest never waits alone. Adding one is just a second `POST /trips/{id}/signup` with `guest_name`. I haven't thought about removing or renaming a guest. Your call.

**Q45.** Once the last 24 hours begin, if places are already free and people are still waiting (for example because a guest booking didn't fit), or an organiser adds places then, should the same "first to accept" email go to everyone waiting?

**A.** Yes. Once the trip is inside the last 24 hours, the late rule applies to any free place. Everyone waiting is emailed and the first to accept gets it.

**Q46.** When an organiser changes a trip's date, start time, title, number of places or contacts, which changes should be emailed, and to whom (people going, people waiting, or both)?

**A.** When a trip is cancelled, everyone signed up or waiting is emailed, and the trip stays in the list marked `cancelled: true`. A trip that vanishes makes people phone. Ask me about specifics.

**Q47.** What time zone is "club time" (for example Europe/London), and does it observe daylight saving, for the 09:00 reminder and the times shown in emails?

**A.** It's the club's own zone, set once as `timezone` in the config. Use an IANA name, `Europe/London` if it isn't set, so yes, it follows summer time. 9:00 has to mean 9:00 on the clock where everyone is.

**Q48.** Once a trip has started, may organisers still add or remove people (for example to correct the record), or is it frozen for them too?

**A.** Once a trip has started, dropping out is refused with a plain message and nobody joins part-way. The record shows who was going. I haven't thought about organisers making corrections afterwards. Your call.

**Q49.** If someone gets a place after the reminder time has already passed (late sign-up or move up from the waiting list), should they get the reminder straight away, or is the confirmation email enough?

**A.** Send them the reminder straight away, just the once.

**Q50.** If a trip is moved to a new date after the reminder has gone out, should a fresh reminder be sent for the new date?

**A.** I haven't thought about that. Your call.

**Q51.** Should members get a confirmation email for things they do themselves (signing up, joining the waiting list, dropping out), or only for things that happen to them?

**A.** I haven't thought about that. Your call.

**Q52.** Should a trip's contacts be emailed when a member drops out, a place changes hands or the trip becomes over-full, and if so, for which events and always or only in the last 24 hours?

**A.** I haven't thought about that. Your call.

**Q53.** When members with a place see who else is going, should guests appear, and if so, how (for example first name and initial like members, or "Mary O. + guest")?

**A.** I haven't thought about that. Your call.

**Q54.** How long should an emailed login link work, can it be used more than once, and how long should a member stay logged in before needing a new one?

**A.** Seven days, and it can be used more than once. Staying logged in lasts 90 days. Members open mail days late and click twice, and nothing here is worth stealing.

**Q55.** If a removed member rejoins with the same email address, should adding them switch their old record back on with its history?

**A.** I haven't thought about that. Your call.
