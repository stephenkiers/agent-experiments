# Questions put to the client, and the client's answers

**Q1.** When someone drops out of a full trip and people are waiting, should the first person on the waiting list automatically get the place (and an email), or should an organiser decide?

**A.** Automatically. The first person waiting gets the place and an email; it's fair and it's no work for the organiser.

**Q2.** When an organiser raises a trip's places and people are waiting, should they be promoted automatically in order?

**A.** Yes, they move up by the normal rules, and each one gets an email.

**Q3.** When an organiser lowers a trip's places below the number already going, should the request be refused, or should people be removed (and if so, should the last to sign up lose their place and be emailed)?

**A.** Neither. Nobody is removed: the trip is simply over-full and takes no more sign-ups, and the organiser sorts it out. The tool doesn't throw anyone off a trip by itself.

**Q4.** Should login links be single-use, and how long should a link stay valid (e.g. single-use, 15 minutes)?

**A.** No. A link should work for 7 days and more than once. Members open mail days late and click twice, and nothing here is worth stealing.

**Q5.** How long should a session last before the member must log in again (e.g. 30 days, ended earlier if the member is deleted)?

**A.** 90 days. They shouldn't have to keep logging in.

**Q6.** If someone who is not a member requests a login link, should the server reply with the same 200 as for a known member and send no email, so outsiders cannot discover who is a member, or return an error?

**A.** Same reply, same status and body, and no mail goes out. Otherwise anyone could find out who's in the club.

**Q7.** Can a member sign up for a trip that has already started or been cancelled, or should such signups be refused?

**A.** Once a trip has started, sign-ups are refused. As for a cancelled trip, I haven't thought about that. Your call.

**Q8.** If a member who is already going or waiting signs up again, should it be harmless (no duplicate, no change of position), and should a member hold at most one place per trip?

**A.** Yes, harmless. It just answers 200 with where they already stand, same place or same position, because they click twice and an error makes them phone. And yes, one booking per member per trip.

**Q9.** If a member who dropped out signs up again, should they go to the back of the waiting list or get a place if one is free, with no special priority?

**A.** No special priority. They go to the back of the waiting list, or get a place if one's free, like anyone else.

**Q10.** When a member is deleted, should their trip places, waiting-list spots and personal data be erased, the freed place go to the next waiting person (with a notification), and their session end?

**A.** Not erased: they're switched off, not deleted, because the club wants its trip history. They can't log in, their places on future trips are freed and go to the next person waiting in the usual way, and past trips still show them. The removed member gets no mail.

**Q11.** When a trip is cancelled, should everyone going or waiting be emailed, and should reminders stop?

**A.** Yes, everyone signed up or waiting gets an email. As for reminders, I haven't thought about that. Your call.

**Q12.** When is the reminder sent (e.g. 24 hours before the trip starts), and should it go only to those going or also to those on the waiting list?

**A.** Two days before, at 09:00 club time, only to people with a place, and it says how to drop out. Two days leaves time to fill a freed seat. Put the numbers in the config as `reminder_days` and `reminder_hour`.

**Q13.** Should a reminder still be sent if someone signs up after the reminder time has already passed (e.g. 3 hours before the trip)?

**A.** Yes, send it to them straight away, once.

**Q14.** When a trip's start time is changed, should those going and waiting be emailed, and should the reminder move to the new time?

**A.** I haven't thought about that. Your call.

**Q15.** Can a member only sign themselves up or drop out, with only organisers able to add or remove other people on a trip?

**A.** Members act only for themselves. An organiser can sign a member up or drop them out on their behalf, by sending `member_id`, and the member gets an email. Some members phone rather than use the tool.

**Q16.** Should organisers also be able to sign up for trips like ordinary members?

**A.** I haven't thought about that. Your call.

**Q17.** Can organisers create other organisers (e.g. POST /members with organiser true), and can an organiser delete another organiser or themselves, or the last remaining organiser?

**A.** I haven't thought about that. Your call.

**Q18.** Should members be able to see who else is going on a trip (names only), or only counts, with names visible to organisers only?

**A.** A member with a place sees who else is going as first name and initial, like "Mary O.", in the `going` list. A member without a place sees only how many are going. Full names are for organisers.

**Q19.** Should members' phone numbers be visible only to organisers and not to other members?

**A.** Yes, organisers only. The committee doesn't want phone numbers getting around.

**Q20.** When a member who is waiting drops out, should everyone behind them simply move up one position with no email?

**A.** Yes, everyone behind them moves up, with no gaps in the order. Whether they get an email, I haven't thought about that. Your call.

**Q21.** Should the server limit repeated login requests and wrong tokens per email and per address to prevent email flooding and guessing (e.g. about 5 requests per email per hour)?

**A.** At most 3 login links per email address per hour, counting addresses that aren't members too. The reply stays the same, but no mail goes out. Wrong tokens I haven't thought about. Your call.

**Q22.** Should cancelled trips still appear in GET /trips (marked as cancelled), and should past trips appear?

**A.** Cancelled trips stay in the list with `cancelled: true`, because a trip that vanishes makes people phone. Past trips are left out unless someone asks for them.

**Q23.** Should the first organiser be created from just an email address at first start, with no default password or other backdoor?

**A.** I haven't thought about that. Your call.

**Q24.** Should an email address be unique among members, and should the comparison be case-insensitive?

**A.** Yes, every member has their own address. Compare them ignoring case and spaces, and refuse a second member with the same address.

**Q25.** Should a trip be allowed to have 0 places?

**A.** I haven't thought about that. Your call.

**Q26.** Are the email files in DATA_DIR/outbox allowed to hold login links in plain text, and should the data folder be readable only by the server's own user?

**A.** I haven't thought about that. Your call.

**Q27.** Should an audit trail record which organiser added, removed or changed members and trips, and is it fine to keep it in DATA_DIR (e.g. a simple log with no personal data beyond member ID)?

**A.** Yes. Anything an organiser does for someone else, or to a trip, gets recorded with who did it and when, and organisers can read it at `GET /log`. It needs email addresses, though, not just IDs: `by` and `member` are addresses, so someone can check when a member says "I never dropped out". Where you keep it is up to you.
