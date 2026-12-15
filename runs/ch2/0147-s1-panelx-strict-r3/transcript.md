# Questions put to the client, and the client's answers

**Q1.** Should login be limited to members already added by an organiser, or can anyone become a member by requesting a login link?

**A.** Only people an organiser has added as members can log in or sign up. Nobody registers themselves. The club knows its members, and open sign-up invites strangers onto trips.

**Q2.** When a place becomes available, should the first waiting member be booked automatically, or offered a place they must accept?

**A.** Booked automatically. The first person waiting gets the place and is emailed. It's fair and it's no work for the organiser.

**Q3.** If members must accept an offered place, how long should they have before it passes to the next person?

**A.** They don't normally have to accept. The freed place is given to the first person waiting automatically, so there's no deadline to set.

**Q4.** Should available places always go to the longest-waiting member, or might some members have priority (e.g. membership type or previous attendance)?

**A.** Always the person who's been waiting longest. First come, first served, no priority.

**Q5.** When should signups close for a trip, and might organisers need to adjust this for individual trips?

**A.** Sign-ups close when the trip starts. Whether organisers need to change that per trip, I haven't thought about. Your call.

**Q6.** Until when may members drop out through the service?

**A.** Until the trip starts. After that it's too late, and they stay down as going.

**Q7.** If someone needs to drop out after that deadline, what should they be told to do, or must it go through an organiser?

**A.** They're told plainly that the trip has started, and the record still shows them as going. Money and reservations are the trip organiser's business, not the tool's.

**Q8.** How close to the trip's start should automatic waiting-list promotions stop?

**A.** 24 hours before the start. Inside that window nobody is moved up. Everyone waiting is emailed and the first to accept gets it, because someone moved up an hour before may never see it. The hours are a setting, `late_window_hours` in the config.

**Q9.** If an organiser reduces capacity below the number already booked, should the change be refused, existing bookings be honoured, or some members lose their places (and if so, how is it decided who)?

**A.** Nobody is removed. The trip is over-full and takes no more sign-ups, and the organiser sorts it out. The tool doesn't throw anyone off a trip by itself.

**Q10.** Do organisers need to sign members up or withdraw them on their behalf, and what other corrections must they be able to make when someone cannot use the service?

**A.** Yes, they can sign a member up or drop them out on their behalf, and the member is emailed, because some members phone. The organiser's call carries `member_id`. As for other corrections, I haven't thought about that. Your call.

**Q11.** Should organisers be able to book themselves onto trips under the same rules as other members?

**A.** I haven't thought about that. Your call.

**Q12.** Should every organiser be able to manage every trip, or only trips they created? Might permissions later be limited by trip or divided into volunteer roles?

**A.** Any organiser can do anything on any trip. Whether permissions get split up later, I haven't thought about. Your call.

**Q13.** Who may grant organiser access to another person or revoke it?

**A.** I haven't thought about that. Your call.

**Q14.** If a trip's date or time changes, should existing bookings remain confirmed or should members have to confirm again?

**A.** I haven't thought about that. Your call.

**Q15.** When a member is removed from the club, should their future bookings and waiting-list entries be withdrawn automatically, with places offered to waiting members?

**A.** Yes. They're switched off, not deleted, and their places on future trips are freed and passed on to whoever's waiting. Past trips still show them, because the club wants its history. The removed member gets no mail.

**Q16.** Which changes should trigger an email to booked and waiting members (e.g. trip detail changes, waiting-list position changes), and which of these will organisers need to adjust themselves?

**A.** The one that matters most to me is a cancelled trip. Everyone signed up or waiting is emailed, and the trip stays in the list marked cancelled so nobody has to phone. Ask me about specifics.

**Q17.** Should organisers receive emails about signups and withdrawals, or monitor attendance through the service?

**A.** I haven't thought about that. Your call.

**Q18.** How long before a trip should its reminder be sent, and should this be fixed across the club or adjustable per trip?

**A.** Two days before, at 09:00 club time. It's one setting for the whole club in the config, `reminder_days` and `reminder_hour`, because the numbers will be argued about at committee. Two days gives time to fill a freed place before the 24-hour rule starts.

**Q19.** Should waiting members receive a reminder too, or only those with places?

**A.** Only those with a place. It's one reminder, and it says how to drop out.

**Q20.** If someone gains a place after the reminder time, should they receive a separate reminder as well as their booking notification?

**A.** Yes. They get the reminder at once, one time.

**Q21.** If a trip is rescheduled after a reminder has been sent, should another reminder be sent before the new start time?

**A.** I haven't thought about that. Your call.

**Q22.** If the service is offline when reminders are due, how late is it still useful to send them?

**A.** Each reminder goes out exactly once, even after a restart. I haven't thought about how late is too late to bother. Your call.

**Q23.** Should members be able to reserve places for guests or family members (or groups), or only themselves?

**A.** One guest per trip per member. The guest is named and takes a place. Partners come along, but more than one crowds members out. The sign-up carries `guest_name`, and the limit is `guest_limit` in the config.

**Q24.** Can members share an email address, or must each member have a unique address identifying their account?

**A.** Every member has their own address. Addresses are compared ignoring case and spaces, and a second member with the same address is refused.

**Q25.** How should a member's name, phone number or email address be corrected without losing their bookings?

**A.** I haven't thought about that. Your call.

**Q26.** If a member loses access to their email or their mailbox is compromised, who may authorise restoring access under a different address?

**A.** I haven't thought about that. Your call.

**Q27.** What trip and contact information must members see in the service and in booking and reminder emails (e.g. meeting point, what the walk involves, organiser contact, help contact for the day)?

**A.** I haven't thought about that. Your call.

**Q28.** Should cancelled and past trips remain visible to members, and must organisers be able to reinstate a cancelled trip with its previous bookings?

**A.** Cancelled trips stay in the list marked cancelled, with `cancelled: true`, so nobody wonders where a trip went. Past trips are left out of the list unless asked for. Reinstating a cancelled trip I haven't thought about. Your call.

**Q29.** Which local time zone should trip times use in the service and in emails?

**A.** The club's own time zone, set once in the config as `timezone`, `Europe/London` if it isn't set. Everyone's in one place, so 9:00 must mean 9:00.

**Q30.** May a member hold places on multiple trips that start at the same time?

**A.** I haven't thought about that. Your call.

**Q31.** Should the waiting list have a maximum size, and should extra places from an increase in capacity go immediately to people waiting?

**A.** A maximum size I haven't thought about. Your call. Extra places from an increase go straight to the people waiting, by the normal rules, with mail.

**Q32.** How long should past trips, attendance lists, booking history and deleted members' personal details be retained, and what must be kept for club records?

**A.** I haven't thought about that. Your call.

**Q33.** Are there safeguarding or confidentiality requirements, such as special restrictions for children or members whose contact details need protection?

**A.** Phone numbers must not get around. A member with a place sees the others going as first name and initial, like "Mary O.". Phone numbers and full names are for organisers only. Anything about children I haven't thought about.

**Q34.** Does the club have an existing privacy or security policy, and who will administer the server and are they trusted to read member details and saved login emails?

**A.** I haven't thought about that. Your call.

**Q35.** Which actions, if any, must have an audit record of who performed them, such as deleting members or changing organiser access?

**A.** Anything an organiser does for someone else, or to a trip, is recorded with who and when, and organisers can read it at `GET /log`. When a member says "I never dropped out", someone has to be able to check.

**Q36.** Will another process collect files from the outbox, what will it do with processed files, and how long should outgoing email files (including login emails) remain there?

**A.** The club will move to a proper mail service later, so how mail is sent should swap by a setting, `MAIL_SENDER`, naming a module with `send(message)`. The outbox is just the default. How long files stay there I haven't thought about. Your call.

**Q37.** Who will monitor the service and respond if saving bookings or writing emails fails?

**A.** If sending a mail fails, the action still succeeds, and the failed mail is kept so organisers can list failures at `GET /mail/failures`. A sign-up mustn't be lost because the mail is down. Who keeps an eye on it I haven't thought about.

**Q38.** How much recent booking data could the club tolerate losing if recovery from a backup is necessary?

**A.** I haven't thought about that. Your call.

**Q39.** Which changes do you already expect after the first version that we should allow for now (e.g. different rules per trip, separate allocations such as drivers, recurring trips, eligibility tied to renewals or another system)?

**A.** The one I'm sure of is that the club will move to a mail service, so how mail is sent should swap by a setting, `MAIL_SENDER`, with no change to the rest. Ask me about specifics.

**Q40.** Will the separately built screens be updated alongside the backend, or will older versions need to keep working when the API changes?

**A.** I haven't thought about that. Your call.

**Q41.** During the late window (the final 24 hours), are freed places reserved for members already on the waiting list, or may any member, including someone who was not waiting, claim one?

**A.** Only people already on the waiting list. Everyone waiting is emailed, and the first of them to accept with `POST /trips/{id}/accept` gets it. Anyone else who tries is told plainly that the place has gone.

**Q42.** If a member signs up with a guest but only one place is available, should both wait until two places are free, or should the member take the place while the guest waits separately?

**A.** They wait together as one booking until two places are free. A guest never holds a place on their own, and the booking with `guest_name` counts as two.

**Q43.** If the first waiting booking needs two places and only one becomes free, should that place be held for them, or go to the next booking that fits?

**A.** It goes to the next booking that fits, so a single goes ahead of them. The pair stays first in line, because an empty seat is worse than a skipped turn.

**Q44.** May a member add a guest after booking their own place, with the guest joining the waiting list if the trip is full?

**A.** No, if the trip is full it's refused with a plain message and their booking stays as it was. A guest never waits alone. Adding a guest later is just a second `POST /trips/{id}/signup` with `guest_name`.

**Q45.** May a member withdraw just their guest while keeping their own place or waiting-list position?

**A.** I haven't thought about that. Your call.

**Q46.** If a member attending with a guest drops out, must the guest also be withdrawn, or may the guest still attend without them?

**A.** The guest goes too. A guest only comes along with the member and never holds a place alone.

**Q47.** How should waiting members accept a late place: by clicking a link in the email, or by logging in and choosing the trip?

**A.** Either way it ends up as `POST /trips/{id}/accept`, which answers with `going`. Whether that's a link in the email or a button on the screen, I haven't thought about. Your call.

**Q48.** If another place becomes free during the late window after waiting members have already been emailed, should everyone still waiting receive a fresh invitation?

**A.** Yes. Each place freed in the last 24 hours goes out to everyone still waiting, and the first to accept gets it.

**Q49.** When someone claims a place offered to everyone waiting during the late window, should the others receive an email saying that place has been taken?

**A.** Yes. As soon as the place is taken, everyone else who was sent the offer gets an email saying it has gone, so nobody thinks they're still in with a chance.

**Q50.** When a trip's title or start time changes, should everyone booked or waiting be emailed immediately, and should this apply to both kinds of change or only to start-time changes?

**A.** I haven't thought about that. Your call.

**Q51.** When the committee changes settings such as the guest limit, late window or reminder schedule, should the changes affect existing future trips or only newly created trips?

**A.** They apply to every trip, existing and new. It's one setting for the whole club in `config.json`, read when the server starts.

**Q52.** When an email fails to send, should the service retry automatically, or only when an organiser requests a resend?

**A.** I haven't thought about that. Your call.

**Q53.** If a mail service times out and we cannot tell whether it accepted an email, would you prefer retrying with a risk of duplicates or withholding it with a risk of the message being missed?

**A.** I haven't thought about that. Your call.
