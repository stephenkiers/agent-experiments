# Questions put to the client, and the client's answers

**Q1.** When a place frees up on a full trip, should the first person waiting be given it automatically (and emailed), or be offered it and have to confirm within a time limit (if so, how long)?

**A.** Given it automatically and emailed. It's fair and it's no work for the organiser.

**Q2.** Should the waiting list always follow sign-up order, or are there priority rules?

**A.** Sign-up order, first come first served. People need to be able to see it's fair.

**Q3.** Should login be restricted to members added by an organiser, or can anyone join by requesting a login link?

**A.** Only members an organiser has added. Nobody registers themselves, because open sign-up invites strangers onto trips.

**Q4.** Is there a dropout deadline (e.g. 24 hours before the start) or can members drop out even after the trip starts, and what should happen to someone who needs to pull out late?

**A.** They can drop out right up to the start. Once the trip has started it's refused with a plain message saying it's started, and they stay listed as going. Money and bookings are the trip organiser's business, not the tool's.

**Q5.** Is there a sign-up deadline, and does it also stop people joining the waiting list?

**A.** The start time is the deadline. Nobody can sign up once the trip has started, and that includes joining the waiting list.

**Q6.** If someone could get a place off the waiting list very close to the trip (e.g. the night before), until what time should automatic promotion still happen?

**A.** Automatic promotion stops 24 hours before the start, set as `late_window_hours` in the config. After that everyone waiting is emailed and the first to accept with `POST /trips/{id}/accept` gets it. Someone moved up an hour before may never see the email, and then the seat goes empty.

**Q7.** If an organiser reduces places below the number already going, should the change be refused, should the latest sign-ups be moved to the waiting list, or should everyone keep their place with the trip over capacity?

**A.** Everyone keeps their place and the trip is over-full. It takes no more sign-ups, and the organiser sorts it out. The tool doesn't throw anyone off a trip by itself.

**Q8.** If an organiser increases the number of places, should waiting people be moved up immediately and in order?

**A.** Yes. They move up by the normal rules straight away, and each one gets an email.

**Q9.** What should happen to bookings and the waiting list when a trip is cancelled?

**A.** The trip stays in the list marked cancelled, with `cancelled: true`, and everyone signed up or waiting is emailed. A trip that just vanishes makes people phone.

**Q10.** Which changes to a trip should be emailed (date/time, title, number of places, other edits, cancellation), and should both those going and those waiting receive them?

**A.** A cancellation goes to everyone, both those going and those waiting. Ask me about specifics.

**Q11.** Should members get emails for sign-up, joining the waiting list, promotion and dropping out, including for their own actions, or only for things done by others?

**A.** When an organiser signs them up or drops them out on their behalf, the member is emailed. Ask me about specifics.

**Q12.** How long before a trip should the reminder be sent, and should there be more than one?

**A.** Just one reminder, 2 days before at 09:00 club time. Those are `reminder_days` and `reminder_hour` in the config. Two days leaves time to fill a freed place before the 24-hour rule starts.

**Q13.** Should reminders go only to people with places, or also to people on the waiting list?

**A.** Only people with a place. It tells them how to drop out.

**Q14.** Can organisers add or remove a particular member on a trip themselves (e.g. for someone who phones in), and can they override the capacity or waiting-list order?

**A.** Yes, an organiser can sign a member up or drop them out by sending their `member_id`, and the member gets an email. Some members phone in. As for overriding capacity or the waiting order, I haven't thought about that. Your call.

**Q15.** Can members bring guests or sign up someone else (e.g. a partner), or is it strictly one place per member?

**A.** A member can bring one named guest per trip, and the guest takes a place. Send it as `guest_name`, and it counts 2 in `places_taken`. Partners come along, but more than one guest would crowd members out.

**Q16.** Do any members share an email address (e.g. couples)? If so, how should they log in separately?

**A.** Every member has their own address. A second member with the same address is refused, and addresses are compared ignoring case and spaces.

**Q17.** Should any organiser be able to manage any trip and member, or only the trips they created?

**A.** Any organiser can do anything on any trip. Each trip also has a list of `contacts` taken from the organisers. It starts as whoever made the trip and can be changed.

**Q18.** May ordinary members see who else is going on a trip (names and/or phone numbers), or only the number of places taken?

**A.** A member with a place sees the others going as first name and initial, like "Mary O.". A member without a place sees only how many are going. Full names and phone numbers are for organisers only, because phone numbers mustn't get around.

**Q19.** Do organisers need to record anything else about a trip, such as meeting place, description, cost or difficulty?

**A.** I haven't thought about that. Your call.

**Q20.** When a member is removed from the club, should they be dropped from all future trips and waiting lists, with waiting people moved up immediately, and should they be told?

**A.** Yes. Their places on future trips are freed and passed on by the normal rules, so waiting people move up. The removed member gets no email.

**Q21.** When a member is removed, should their trip history and personal information be kept or erased, and can they be re-added later with the same email address?

**A.** Keep it. They're switched off, not deleted, so past trips still show them, because the club wants its history. Re-adding them later I haven't thought about. Your call.

**Q22.** If someone drops out and signs up again, should they go to the back of the queue?

**A.** Yes, they go to the back.

**Q23.** Is there a limit on how many upcoming trips one member can sign up or wait for, or any rule against overlapping trips?

**A.** I haven't thought about that. Your call.

**Q24.** Should organisers also be able to sign up for trips as ordinary members?

**A.** I haven't thought about that. Your call.

**Q25.** Do organisers need a way to edit a member's details, or to create other organisers or promote a member to organiser after they've been added?

**A.** I haven't thought about that. Your call.

**Q26.** Should the service prevent deletion of the last organiser?

**A.** I haven't thought about that. Your call.

**Q27.** What local time zone is the club in, so that trip dates and times in emails read correctly?

**A.** Set it once in the config as `timezone`, defaulting to Europe/London. Every time sent or shown uses it, written as 24-hour HH:MM. Everyone's in one place, so "9:00" must mean 9:00.

**Q28.** Should organisers be emailed about anything, such as a late drop-out or a trip becoming full?

**A.** I haven't thought about that. Your call.

**Q29.** If a trip's start time changes after a reminder has been sent, should another reminder be scheduled?

**A.** I haven't thought about that. Your call.

**Q30.** If someone signs up or is promoted after the reminder time, should they receive a reminder immediately?

**A.** Yes, they get the reminder at once, one time.

**Q31.** Are there restrictions on changing a trip's start time, such as moving it into the past?

**A.** I haven't thought about that. Your call.

**Q32.** Should a cancelled trip stay visible to members marked as cancelled, and can it ever be reinstated?

**A.** Yes, it stays in the list marked cancelled. Reinstating one I haven't thought about. Your call.

**Q33.** Should members see past or already started trips or only upcoming ones, and should organisers be able to edit past trips?

**A.** Trips are listed soonest first, and past trips are left out unless someone asks for them. Editing past trips I haven't thought about. Your call.

**Q34.** How long should an emailed login link remain valid, and should it work only once?

**A.** Seven days, and it can be used more than once. Members open email days late and click twice, and nothing here is worth stealing.

**Q35.** How long should a member stay logged in before needing a new link?

**A.** 90 days.

**Q36.** Should requesting a new login link invalidate previously issued unused links?

**A.** I haven't thought about that. Your call.

**Q37.** Should reminders and other emails include organiser contact details, and if so whose?

**A.** Yes. Mail is plain text, and replies go to the trip's contacts by name, never a no-reply address. Put them in `reply_to`, taken from the trip's `contacts`, and use the `club_contact` from the config if there are none. Members reply to emails, so a person has to get them.

**Q38.** If the service restarts after a reminder was due, should it send the missed reminder provided the trip has not started?

**A.** Yes. Each reminder is sent exactly once, restart or not.

**Q39.** Should waiting members be emailed whenever their waiting-list position changes?

**A.** I haven't thought about that. Your call.

**Q40.** Do you need organisers to mark attendance or no-shows after a trip?

**A.** I haven't thought about that. Your call.

**Q41.** If a member brings a guest, must both get places together, or may the member take one available place while the guest waits?

**A.** Together. A member and their guest are one booking, and a guest never waits on their own or holds a place without the member.

**Q42.** If the first waiting booking needs two places but only one is free, should that place stay reserved until two are available, or go to the next booking that fits?

**A.** It goes to the next booking that fits, so a single waiting behind them gets it. The pair stays first in line, because an empty seat is worse than a skipped turn.

**Q43.** While a place is free in the last 24 hours and people are still waiting, can someone who isn't on the waiting list sign up and take it, or must they join the waiting list and accept an offer?

**A.** I haven't thought about that. Your call.

**Q44.** Can anyone currently waiting use the late-window accept endpoint, including someone who joined after the vacancy email, or only people sent that email?

**A.** I haven't thought about that. Your call.

**Q45.** Can a member who is already signed up or waiting add, rename or remove their guest without losing their place or turn?

**A.** I haven't thought about that. Your call.

**Q46.** Which edits to a trip should be emailed (start date or time, title, number of places), and should each go to those going, those waiting, or both, beyond the emails to people gaining a place or receiving a vacancy offer?

**A.** A cancellation goes to everyone, both those going and those waiting. Changes to the start time, title or number of places I haven't thought about. Your call.

**Q47.** If another place becomes free during the late window, should everyone still waiting receive a fresh vacancy email even if they already received an earlier offer?

**A.** Yes. Every time a place frees in the last 24 hours, everyone waiting is emailed and the first to accept gets it. Otherwise the seat may go empty.

**Q48.** For a member's own actions (getting a place, joining the waiting list, dropping out), which should send them a confirmation email?

**A.** Getting a place off the waiting list sends them an email. Confirmations for signing up themselves, joining the waiting list or dropping out I haven't thought about. Your call.

**Q49.** What exactly should a member with a place receive from `GET /trips/{id}` about others (field names and shape), and how should guests appear to members and to organisers?

**A.** They get `going` as a list like `{"name": "Mary O."}`, first word of the name plus the initial of the last word, or a one-word name whole, alongside their own `me` with `status`. Organisers see `guest_name` on the entry in their `going` and `waiting` lists. How guests show to members I haven't thought about, so that's your call.

**Q50.** How should `contacts` be set and returned through the API (for example `contacts` as a list of organiser member ids on `PATCH /trips/{id}`)?

**A.** Yes, `contacts` is a list of organiser member ids, set with `PATCH /trips/{id}`. It starts as whoever made the trip.

**Q51.** What format should `reply_to` take in the mail file (a list of email addresses, or "Name <email>" strings), and what does `club_contact` in the config look like?

**A.** `reply_to` is a list of plain email addresses. `club_contact` in the config is just an address.

**Q52.** How should a caller ask for past trips to be included (for example `GET /trips?past=true`)?

**A.** I haven't thought about that. Your call.

**Q53.** What file name, location and format should the config have (for example `config.json` in `DATA_DIR`)?

**A.** `config.json` in `DATA_DIR`, plain JSON, read when the server starts, and every key is optional. The numbers will be argued about at the next committee meeting, so they mustn't be in the code.
