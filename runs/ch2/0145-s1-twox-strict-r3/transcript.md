# Questions put to the client, and the client's answers

**Q1.** May only members added by an organiser log in, or should requesting a login link create a new membership?

**A.** Only people an organiser has added as members can log in or sign up. Nobody registers themselves, so a link request for an unknown address creates nothing. The club knows its members, and open sign-up invites strangers on to trips.

**Q2.** When a place becomes free, should the first person waiting receive it automatically, or must they accept an offer before a deadline?

**A.** It goes automatically to the first person waiting, and they're emailed. It's fair, and it's no work for the organiser.

**Q3.** Should the waiting list always follow signup order, or do some members have priority?

**A.** Sign-up order. First come, first served, and nobody gets priority.

**Q4.** When should signups close relative to the trip's start time?

**A.** Nobody can sign up once the trip has started.

**Q5.** When should members stop being allowed to drop out through the service?

**A.** Once the trip has started it's too late. Refuse it with a plain message saying the trip has started, and keep them shown as going. Money and reservations are the organiser's business, not the tool's.

**Q6.** What should happen if an organiser reduces a trip's capacity below the number of people already holding places?

**A.** Nobody is removed. The trip is over-full and takes no more sign-ups, and the organiser sorts it out. The tool doesn't throw anyone off a trip by itself.

**Q7.** Should increasing a trip's capacity immediately allocate the new places to people waiting?

**A.** Yes. The people waiting move up by the normal rules and get an email.

**Q8.** If waiting members must accept a place offer, how long should they have before it passes to the next person?

**A.** Normally they don't have to accept anything, because the place is just given to them. In the last 24 hours before a trip it isn't given automatically. Everyone waiting is emailed and the first to accept gets it, because someone moved up an hour before might never see it.

**Q9.** If offers require acceptance, may we extend the HTTP contract with an endpoint for accepting them?

**A.** Yes. Make it `POST /trips/{id}/accept` with an empty `{}` body, and have it answer 200 with `{"status": "going"}`.

**Q10.** If a member drops out and later signs up again, should they join the end of the waiting list?

**A.** Yes, they go to the back.

**Q11.** Which events should trigger an email to the affected member, such as getting a place, joining or moving up the waiting list, dropping out, or having their membership removed?

**A.** The one that matters most is that when a freed place goes to someone, they're emailed. Ask me about specifics.

**Q12.** Which trip changes should trigger emails to the people signed up, including those waiting?

**A.** Cancellation is the one that matters most: everyone signed up or waiting gets an email. Ask me about specifics.

**Q13.** When a trip is cancelled, should everyone going or waiting receive a cancellation email?

**A.** Yes, everyone signed up or waiting is emailed. The trip also stays in the list, marked `cancelled: true`, because a trip that vanishes makes people phone.

**Q14.** How long before a trip should its reminder email be sent?

**A.** Two days before, at 09:00 club time. That leaves time to fill a freed place before the 24-hour rule starts. Keep them as `reminder_days` and `reminder_hour` in the config, because the committee will argue about them.

**Q15.** Should reminders go only to people with places, or also to those waiting?

**A.** Only people with a place. It's one reminder, and it says how to drop out.

**Q16.** When a member is deleted, should their future bookings be removed immediately and the freed places offered or allocated to waiting members?

**A.** They aren't deleted, they're switched off. Their places on future trips are freed and passed on to the people waiting by the normal rules. The club wants its trip history, and the freed places must go to others.

**Q17.** Should deleting a member erase their personal details from past attendance records and stored outgoing emails as well?

**A.** No. They're switched off, not deleted, and past trips still show them, because the club wants its trip history.

**Q18.** Should someone who gets a place after the reminder time has passed receive an immediate reminder in addition to their booking confirmation?

**A.** Yes. Send them the reminder at once, one time.

**Q19.** If a trip's start time changes after a reminder has already been sent, should another reminder be sent at the new reminder time?

**A.** I haven't thought about that. Your call.

**Q20.** If the server was stopped when a reminder became due, how late may it send that reminder after restarting?

**A.** It should still go out after the restart, and each reminder is sent exactly once. I haven't thought about a cut-off beyond that.

**Q21.** May organisers create additional organisers through the existing member-creation endpoint?

**A.** I haven't thought about that. Your call.

**Q22.** Should organisers be able to sign up for trips themselves under the same rules as other members?

**A.** I haven't thought about that. Your call.

**Q23.** How long should an emailed login link remain valid?

**A.** Seven days, and it can be used more than once. Members open mail days late and click twice, and nothing here is worth stealing.

**Q24.** How long should a login session remain valid?

**A.** Ninety days.

**Q25.** Should requesting a new login link invalidate any earlier unused links for that member?

**A.** No. Every link works for its 7 days. They open old emails late, so an older link should still work.

**Q26.** Should organisers receive emails about signups and dropouts?

**A.** I haven't thought about that. Your call.

**Q27.** Should cancelled trips remain visible in the trip list?

**A.** Yes. It stays in the list marked cancelled, with `cancelled: true`. A trip that vanishes makes people phone.

**Q28.** Should past trips remain visible to members, organisers, or both?

**A.** List trips soonest first, and leave past trips out unless someone asks for them.

**Q29.** In the last 24 hours, if a freed place has been offered to waiting members, should a new signup join the waiting list and receive the same offer, or can they take that place immediately?

**A.** I haven't thought about that. Your call.

**Q30.** May someone who joins the waiting list after an offer email was sent accept that offer?

**A.** I haven't thought about that. Your call.

**Q31.** What time zone should “club time” use for reminders (for example, Europe/London or America/Vancouver), including daylight-saving changes?

**A.** The club's own time zone, set once, and used for everything that's sent or shown. Put it in `DATA_DIR/config.json` as `timezone`, an IANA name, with `Europe/London` if it's missing. Everyone is in one place, so 9:00 has to mean 9:00 on the clock that day.

**Q32.** Which trip edits should trigger an email to everyone going or waiting: changes to the title, start time, capacity, or all three?

**A.** I haven't thought about that. Your call.

**Q33.** Should members receive a confirmation email when they initially get a place or join the waiting list?

**A.** I haven't thought about that. Your call.

**Q34.** Should members receive a confirmation email when they drop out?

**A.** I haven't thought about that. Your call.
