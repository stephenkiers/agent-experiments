# Questions put to the client, and the client's answers

**Q1.** When a place comes free, should the first person waiting get it automatically and be emailed (my suggestion), or be offered it and have to accept within a time limit?

**A.** Automatically, and they're emailed. It's fair and it's no work for the organiser.

**Q2.** Is there a point before a trip after which members can no longer drop out themselves? (Suggestion: no, they can drop out until the trip starts.)

**A.** No, they can drop out right up until the trip starts. Better a freed seat than an empty one.

**Q3.** Is there a point before a trip after which new sign-ups close? (Suggestion: they close when the trip starts.)

**A.** Yes, sign-ups close when the trip starts.

**Q4.** Is there a point before a trip after which people are no longer moved up automatically from the waiting list, because it is too short notice? (Suggestion: no, move them up until the trip starts.)

**A.** Yes, the last 24 hours. In that window nobody is moved up automatically: everyone waiting is emailed and the first to accept gets it, with `POST /trips/{id}/accept`. Someone moved up an hour before may never see it, and the seat goes empty. Put the hours in the config as `late_window_hours`.

**Q5.** If an organiser cuts the number of places below the number already going, what should happen? (Suggestion: the most recent to get a place move to the front of the waiting list and are emailed. The alternatives are to refuse the change, or to let everyone keep their place.)

**A.** Nobody is removed. The trip is just over-full and takes no more sign-ups, and the organiser sorts it out. The tool doesn't throw anyone off a trip by itself.

**Q6.** Is there any limit on how many trips a member can be signed up or waiting for, including two at the same time? (Suggestion: no limit.)

**A.** I haven't thought about that. Your call.

**Q7.** Can members bring guests, who would take up places? (Suggestion: no.)

**A.** Yes, one guest per trip, named, and they take a place. Partners come along, and more than one would crowd members out. Put it on the sign-up as `guest_name`.

**Q8.** Should organisers be able to sign a member up or take them off a trip on their behalf, for example someone who phones in? (Suggestion: yes.)

**A.** Yes, and the member gets an email about it. Some members phone. The organiser's call carries the `member_id`.

**Q9.** If so, may an organiser put someone on a full trip, over the limit or ahead of the waiting list? (Suggestion: no, the same rules apply.)

**A.** I haven't thought about that. Your call.

**Q10.** Can organisers go on trips themselves, taking a place like anyone else? (Suggestion: yes.)

**A.** I haven't thought about that. Your call.

**Q11.** Can any organiser edit or cancel any trip and see its list, or does each trip have its own leader who alone manages it? (Suggestion: any organiser.)

**A.** Any organiser can do anything on any trip. There are six of us and no spare time.

**Q12.** What should ordinary members see about who else is on a trip: nothing but the number of places taken (my suggestion), or names too? Phone numbers would stay organiser-only.

**A.** A member who has a place sees the others going as first name and initial, like "Mary O.", in a `going` list. A member without a place sees only how many are going. Full names and phone numbers are for organisers only.

**Q13.** Should cancelled and past trips still appear in the trip list? (Suggestion: yes, with cancelled ones marked, so the screens can filter them.)

**A.** Cancelled trips stay in the list marked `cancelled: true`, because a trip that vanishes makes people phone. Past trips are left out unless someone asks for them.

**Q14.** How long before a trip should the reminder go out? (Suggestion: 48 hours.)

**A.** Two days before, at 09:00 club time. That gives time to fill a freed place before the last 24 hours. Make them settings, `reminder_days` and `reminder_hour`.

**Q15.** Should people on the waiting list get any reminder? (Suggestion: no, only those with a place.)

**A.** No, only people with a place.

**Q16.** If someone gets a place after the reminder has already gone out, should they get one straight away? (Suggestion: yes.)

**A.** Yes, send it to them straight away, once.

**Q17.** If a trip's date or time changes after the reminder was sent, should a new reminder go out before the new time? (Suggestion: yes.)

**A.** I haven't thought about that. Your call.

**Q18.** Which of a member's own actions should be confirmed by email: getting a place, joining the waiting list, dropping out? (Suggestion: all three.)

**A.** I haven't thought about that. Your call.

**Q19.** Which changes to a trip should be emailed to those going and waiting: date or time, title, number of places? (Suggestion: date or time, and title. Cancellation is always emailed.)

**A.** I haven't thought about that. Your call.

**Q20.** Should organisers be emailed when someone drops out? (Suggestion: no.)

**A.** I haven't thought about that. Your call.

**Q21.** What time zone should dates and times in emails be shown in? (Suggestion: UK time, Europe/London.)

**A.** The club's own time zone, set once in the config as `timezone`, and Europe/London if it isn't set. Everyone's in one place, so 9:00 must mean 9:00.

**Q22.** Can people join by themselves, or do only organisers add members? (Suggestion: only organisers. A login request from an unknown address sends nothing and does not reveal that it is unknown.)

**A.** Only organisers add members, with `POST /members`. The club knows its members, and open sign-up would invite strangers on to trips. And yes, an unknown address gets exactly the same reply as a member's, so nobody can find out who's in the club.

**Q23.** When a member is removed from the club, should they be taken off all upcoming trips, with the next people waiting moved up? (Suggestion: yes.)

**A.** Yes. Their places on upcoming trips are freed and passed on to the people waiting by the normal rules.

**Q24.** Should a removed member's personal details (name, email, phone) be erased, or kept on record, including in past trip lists? (Suggestion: erased.)

**A.** Kept. They're switched off, not deleted, and past trips still show them. The club wants its trip history.

**Q25.** Should a newly added member get a welcome email? (Suggestion: yes.)

**A.** I haven't thought about that. Your call.

**Q26.** How long should an emailed login link work, assuming it can be used only once? (Suggestion: 1 hour.)

**A.** It shouldn't be single use. Make it work for 7 days and more than once. Half of them don't open the email till the weekend, and they click twice.

**Q27.** How long should someone stay logged in before needing a new link? (Suggestion: 30 days.)

**A.** 90 days. Nothing here is worth stealing.

**Q28.** Is there anything else the club does by custom or rule that the service should follow, such as priority for some members, fees or deposits, or penalties for late drop-outs?

**A.** Nothing comes to mind. Ask me about anything specific.

**Q29.** A member signs up with a guest and only one place is left. Should they both go on the waiting list (my suggestion), or should the member take the place and the guest wait?

**A.** Both go on the waiting list. A member and their guest are one booking, and a guest never holds a place or waits on their own.

**Q30.** One place comes free, but the first person waiting has a guest and needs two. Should the place go to the next person waiting who fits, with the pair keeping their position at the front (my suggestion), or be held empty until two are free?

**A.** The place goes to the next person waiting who needs only one, and the pair stay first in line. An empty seat is worse than a skipped turn.

**Q31.** Can someone add, rename or remove their guest after signing up, without losing their own place or position? (Suggestion: yes, until the trip starts. Someone who already has a place can add a guest only if a place is free and nobody is waiting for it.)

**A.** Adding a guest later is just a second sign-up carrying `guest_name`. If the trip is full, it's refused with a plain message and their booking stays as it was, because a guest never waits on their own. Renaming or removing a guest I haven't thought about. Your call.

**Q32.** When a member with a place looks at who else is going, should guests be listed too, also as first name and initial? (Suggestion: yes.)

**A.** I haven't thought about that. Your call.

**Q33.** In the last 24 hours, a place is free and people are waiting to accept it. Someone new signs up. Should they join the end of the waiting list, and be able to accept the place like the others waiting (my suggestion), or be given the free place at once?

**A.** I haven't thought about that. Your call.

**Q34.** Where would you like the settings (`late_window_hours`, `reminder_days`, `reminder_hour`, `timezone`) kept? (Suggestion: a `config.json` file next to `server.py`, with any setting left out taking its default.)

**A.** Not next to `server.py`. Put it in `DATA_DIR/config.json`, and yes, any setting left out takes its default. The numbers will be argued about at the next committee meeting, so they mustn't be in the code.
