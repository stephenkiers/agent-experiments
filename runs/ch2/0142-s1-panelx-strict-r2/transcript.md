# Questions put to the client, and the client's answers

**Q1.** Should login be restricted to members added by an organiser, or may anyone with an email address request a login link and join the club?

**A.** Only people an organiser has added as members can log in or sign up. Nobody registers themselves, because the club knows its members and open sign-up invites strangers on to trips.

**Q2.** When a place becomes available, should the first person waiting get it automatically, or receive an offer they must accept?

**A.** The first person waiting gets it automatically, and they're emailed. It's fair and it's no work for the organiser.

**Q3.** Should waiting-list priority always follow the order people joined, or might you need exceptions such as priorities, ballots or places reserved for particular members?

**A.** First come, first served, in the order people joined. No priorities or ballots; a member should be able to see where they stand.

**Q4.** If places are offered for acceptance, how long should someone have to respond before the offer passes to the next person?

**A.** Offers don't pass from one person to the next. Inside the last 24 hours everyone waiting is emailed at once, and the first to accept with `POST /trips/{id}/accept` gets the place.

**Q5.** Do you expect each member to book only for themselves, or will they need extra places for guests, family members or groups?

**A.** A member may bring one guest per trip. The guest is named and takes a place; call the field `guest_name`. Partners come along, but more than one would crowd members out.

**Q6.** Might eligibility for a trip depend on membership status, experience, age or other qualifications?

**A.** I haven't thought about that. Your call.

**Q7.** Are paid trips, deposits or cancellation charges likely to be introduced?

**A.** I haven't thought about that. Your call.

**Q8.** Which booking rules, such as deadlines or restrictions on dropping out, might need to differ between trips rather than apply to the whole club?

**A.** None. The rules are the same for the whole club, and the numbers live in `DATA_DIR/config.json` so the committee can change them. They'll be argued about at the next meeting.

**Q9.** If an organiser reduces a trip's places below the number already booked, should we refuse the change, keep existing bookings, or move some people to the waiting list?

**A.** Keep everyone. The trip is over-full and takes no more sign-ups, and the organiser sorts it out. The tool doesn't throw anyone off a trip by itself.

**Q10.** How close to a trip's start should members be allowed to sign up or join the waiting list?

**A.** Right up to the start. Once the trip has started, nobody can sign up.

**Q11.** Should members be able to drop out right up to departure, or should late withdrawals require contacting an organiser?

**A.** They can drop out themselves, right up to the start. No need to phone an organiser, and the freed place still gets filled.

**Q12.** How close to a trip's start should automatic offers or promotions from the waiting list stop?

**A.** In the last 24 hours. From then on a freed place isn't given out automatically. Everyone waiting is emailed, and the first to accept with `POST /trips/{id}/accept` gets it. Someone moved up an hour before might never see the email, and the seat would go empty.

**Q13.** When a member is removed from the club, should their future bookings and waiting-list entries be withdrawn immediately, releasing places to people waiting?

**A.** Yes. They're switched off, not deleted, and their places on future trips are freed and passed on by the usual rules. Past trips still show them, and the removed member gets no mail.

**Q14.** When someone is removed as a member, should their access end immediately, including existing sessions and unused login links?

**A.** Yes. Once they're switched off, they can't log in.

**Q15.** Will the service hold children's details or other information subject to special safeguarding or privacy rules?

**A.** I haven't thought about that. Your call.

**Q16.** Should every organiser have the same access to every trip, including attendee lists and phone numbers, or do you need separate roles such as membership administrator or leader of particular trips?

**A.** Every organiser can do anything on any trip. No separate roles; there are only six of them.

**Q17.** Should members be able to see who else is going or waiting, or only attendance totals and their own booking status and queue position?

**A.** A member with a place sees who else is going as first name and initial, like "Mary O.", in `going`. A member without a place sees only how many are going. Nobody but organisers sees the waiting list; a member just sees their own position under `me`.

**Q18.** Who is allowed to grant or revoke organiser access after the first organiser is created?

**A.** I haven't thought about that. Your call.

**Q19.** Should organisers be allowed to remove other organisers, including the club's last organiser?

**A.** I haven't thought about that. Your call.

**Q20.** Do organisers need to book or withdraw places on behalf of members who cannot use the service themselves?

**A.** Yes, some members phone. An organiser can sign a member up or drop them out by passing `member_id`, and the member is emailed.

**Q21.** Do walk leaders count towards a trip's place limit?

**A.** I haven't thought about that. Your call.

**Q22.** Should organisers also be able to sign up for trips as participants?

**A.** I haven't thought about that. Your call.

**Q23.** What information beyond the title and start time do members need to attend safely, such as a meeting point, difficulty level or organiser contact?

**A.** I haven't thought about that. Your call.

**Q24.** Which booking and trip changes should trigger emails to members: getting a place, joining the waiting list, dropping out, promotion, edits to trip details or cancellation?

**A.** Anyone who gets a place off the waiting list must be emailed. A member who thought they weren't going and wasn't told otherwise is exactly what we're trying to avoid. Ask me about specifics.

**Q25.** When a trip's date or time changes, should existing bookings remain confirmed, or must members confirm again?

**A.** I haven't thought about that. Your call.

**Q26.** When an organiser cancels a trip, who should be emailed: people with places, people waiting, or everyone who ever signed up?

**A.** Everyone signed up or waiting is emailed. The trip stays in the list marked `"cancelled": true`, because a trip that vanishes makes people phone.

**Q27.** How long before departure should the reminder email be sent?

**A.** Two days before, at 09:00 club time, set by `reminder_days` and `reminder_hour` in the config. Two days gives time to fill a freed place before the 24-hour rule starts.

**Q28.** Should people still on the waiting list receive a reminder, and if so, what should it tell them to do?

**A.** No. The reminder goes only to people with a place.

**Q29.** If someone gets a place after the reminder time, should they receive a reminder immediately as well as their booking confirmation?

**A.** Yes. They get the reminder at once, one time.

**Q30.** If a trip is rescheduled after its reminder has been sent, should another reminder be sent before the new start time?

**A.** I haven't thought about that. Your call.

**Q31.** Should people waiting receive an email every time their queue position changes, or only when they join the list or get a place?

**A.** I haven't thought about that. Your call.

**Q32.** Should organisers receive emails about signups, withdrawals and promotions, especially close to departure, or just monitor them through the service?

**A.** I haven't thought about that. Your call.

**Q33.** Which local time zone should be used for trip times in emails?

**A.** The club's own time zone, set once as `timezone` in the config, with `Europe/London` if it's not set. Everyone is in one place, and "9:00" must mean 9:00.

**Q34.** How should a member who cannot access their recorded email address prove their identity and regain access?

**A.** I haven't thought about that. Your call.

**Q35.** May several members share an email address, given that anyone with access to that mailbox could use its login links?

**A.** No. Every member has their own address, and a second member with the same address is refused. Addresses are compared ignoring case and spaces.

**Q36.** Does the club need to suspend or ban someone so that they cannot regain access simply by being added again?

**A.** I haven't thought about that. Your call.

**Q37.** What personal information or booking history, if any, must be retained after a member is removed, and for how long?

**A.** They're switched off, not deleted, so past trips still show them. The club wants its trip history. How long to keep it I haven't thought about.

**Q38.** Are any trip details sensitive enough that only invited members, rather than everyone logged in, should see them?

**A.** I haven't thought about that. Your call.

**Q39.** How long should outgoing email files be kept, given that they contain login links and member or trip information?

**A.** I haven't thought about that. Your call.

**Q40.** After an outage, should overdue reminders still be sent if the trip has not yet started?

**A.** Yes. Each reminder is sent exactly once, whatever restarts or clock jumps happen around the reminder time.

**Q41.** When a member signs up with a guest but only one place is available, should both wait together, or should the member take the place while the guest waits?

**A.** They wait together. A member and their guest are one booking, and a guest never holds a place or waits on their own.

**Q42.** If the first waiting booking needs two places and only one is free, should that place stay empty until both fit, or go to the next booking that fits?

**A.** It goes to the next booking that fits, so a single goes ahead of the pair. The pair stays first in line and moves up when two places are free. An empty seat is worse than a skipped turn.

**Q43.** During the last 24 hours, should free places be reserved for people already waiting, or may someone who was not waiting take one through normal signup?

**A.** I haven't thought about that. Your call.

**Q44.** Should members be able to add or remove a guest after signing up, without withdrawing their whole booking?

**A.** They can add one later by signing up again with `guest_name` on a second `POST /trips/{id}/signup`. I haven't thought about removing a guest. Your call.

**Q45.** If a member already has a place and later wants to add a guest, should they keep their own place and have the guest wait if necessary?

**A.** No. If the trip is full, adding the guest is refused with a plain message and their booking stays as it was. A guest never waits alone.

**Q46.** If adding a guest requires joining the waiting list, should that booking retain the member's original queue position or join at the back?

**A.** It doesn't come to that. Adding a guest on a full trip is refused with a plain message and the booking is left as it was, so nobody goes on the waiting list for it.

**Q47.** When the final 24 hours begin, should any places still unfilled trigger an email inviting everyone waiting to accept?

**A.** Yes. Once the trip is inside the last 24 hours, a free place goes to whoever accepts first, so everyone waiting is emailed.

**Q48.** If another place opens during the last 24 hours, should everyone still waiting receive another email, even if they already received an invitation to accept?

**A.** Yes. Every place freed in the last 24 hours goes out to everyone waiting, and the first to accept gets it. Someone moved up at the last minute might never see it.

**Q49.** If a place remains available during the last 24 hours, should someone newly joining the waiting list immediately receive an invitation to accept it?

**A.** I haven't thought about that. Your call.

**Q50.** If a trip is moved to a different date or time, should outstanding invitations to accept places remain valid, or, if it is now more than 24 hours away, be replaced by automatic promotion in waiting-list order?

**A.** I haven't thought about that. Your call.

**Q51.** Should organisers be able to accept a last-minute place on behalf of a waiting member who phones them, or must members accept personally?

**A.** I haven't thought about that. Your call.

**Q52.** When the committee changes config.json, should the new rules apply to existing trips and waiting lists or only to newly created trips, and should they take effect immediately or only after a service restart?

**A.** The settings in `DATA_DIR/config.json` are read at start, so a change takes effect after a restart. After that they apply to every trip. It's one set of rules for the whole club.

**Q53.** Which trip edits should email everyone booked or waiting: changes to the title, start time, capacity, or all three?

**A.** I haven't thought about that. Your call.

**Q54.** For members making their own bookings, which actions should send a confirmation email: getting a place immediately, joining or leaving the waiting list, and withdrawing?

**A.** I haven't thought about that. Your call.

**Q55.** Should guests' names appear alongside members' abbreviated names in the attendee list shown to members with places, or be visible only to organisers and the member bringing them, and if shown, in what format?

**A.** I haven't thought about that. Your call.
