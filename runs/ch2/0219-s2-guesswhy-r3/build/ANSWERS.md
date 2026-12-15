# Questions put to the client, and the client's answers

**Q1.** When a place frees up on a full trip, should the first person waiting get it automatically (with an email), or be offered it and have to confirm by a deadline before it passes to the next? Might the order ever be decided by something other than who joined first, such as priority for newer members, a ballot or manual reordering?

**A.** The first person waiting gets it automatically and is emailed, with no confirming. It's fair and it's no work for the organiser. The order is first come, first served and nothing else.

**Q2.** Is there a deadline after which members can no longer drop out themselves and must contact an organiser, and might it differ from trip to trip?

**A.** I haven't thought about that. Your call.

**Q3.** Should the waiting list stop moving at some point before a trip (e.g. 24 or 48 hours), so nobody is given a place too late to use it? If so, what should happen to a place freed after that?

**A.** Yes. In the last 24 hours before a trip a freed place isn't handed out automatically, because someone moved up an hour before may never see it. Everyone waiting is emailed and the first to accept gets it, with `POST /trips/{id}/accept`. The 24 lives in the config as `late_window_hours`.

**Q4.** Can organisers add or remove a particular member on a trip on their behalf (e.g. someone who phones or has no easy email access), including going over the limit?

**A.** Yes, an organiser can sign a member up or drop them out on their behalf by passing `member_id`, and the member gets an email about it. Some members phone, so it has to work. Going over the limit I haven't thought about. Your call.

**Q5.** If an organiser reduces places below the number already going, should the change be refused, should the last to get a place move to the front of the waiting list, or should everyone keep their place with the trip over capacity?

**A.** Everyone keeps their place and the trip is over-full. It takes no more sign-ups and the organiser sorts it out. The tool doesn't throw anyone off a trip by itself.

**Q6.** May ordinary members see who else is going or waiting (names only, never phone numbers), or only the counts and their own status, with names and numbers visible to organisers alone?

**A.** A member who has a place sees the others going as first name and initial, like "Mary O.", in a `going` list. A member without a place sees only how many are going. Full names and phone numbers are for organisers only, because phone numbers mustn't get around.

**Q7.** Is it strictly one place per member, or might members bring guests or book for other people, such as family?

**A.** A member may bring one guest per trip. The guest is named with `guest_name` and takes a place. Partners come along, but more than one guest would crowd members out.

**Q8.** Do any members share an email address, such as couples, and if so how should they sign up as separate people?

**A.** Every member has to have their own address, and adding a second member with the same address is refused. Addresses are compared ignoring case and spaces.

**Q9.** Do members need to see more than title, start time and places, such as meeting point, description, difficulty, distance, cost, what to bring, or an end date for multi-day trips?

**A.** I haven't thought about that. Your call.

**Q10.** Until when can members sign up or join the waiting list (right up to the start?), and do trips need an opening or closing date for sign-up? Do you expect these rules to change or vary between trips?

**A.** Right up to the start. Nobody can sign up once the trip has started. Opening or closing dates, and whether that varies, I haven't thought about. Your call.

**Q11.** Is there any limit on how many upcoming trips or waiting lists one member can be on, including trips on the same day or overlapping?

**A.** I haven't thought about that. Your call.

**Q12.** How long before a trip should the reminder go out, should there be just one, might this vary by trip, and should people on the waiting list get one too?

**A.** One reminder, 2 days before at 09:00 club time, and only to people with a place. It should say how to drop out. Two days gives time to fill a freed place before the 24-hour rule starts. It's set once for the club in the config as `reminder_days` and `reminder_hour`, not per trip.

**Q13.** If someone gets a place after the reminder time has passed (late sign-up or promotion), should they get a reminder straight away?

**A.** Yes. They get the reminder straight away, once.

**Q14.** If a trip's date or time changes, should everyone keep their place or have to confirm again, and should a new reminder be sent even if one has already gone out?

**A.** I haven't thought about that. Your call.

**Q15.** Which changes (new time, new title, places, cancellation) should be emailed, and to those going only or those waiting too? Should a cancellation include a reason?

**A.** A cancellation is emailed to everyone signed up or waiting. The trip stays in the list with `cancelled: true`, because a trip that vanishes makes people phone. The other changes and a reason I haven't thought about. Your call.

**Q16.** Can there be several organisers who can each add or remove members and other organisers (including the first one), or should some of that be reserved for one person, bearing in mind the club must never be left with no organiser?

**A.** Any organiser can do anything on any trip. Whether some of it is reserved for one person I haven't thought about. Your call.

**Q17.** Should every organiser manage every trip, or only those they created? Does each trip need a named leader, or a leader role that can manage only that trip?

**A.** Every organiser can manage every trip. Each trip has `contacts`, a list of organisers that starts as whoever made it and can be changed with `PATCH /trips/{id}`, and replies to that trip's mail go to all of them. If none are left, replies go to the `club_contact` in the config.

**Q18.** When a member is removed from the club, should they be logged out at once, taken off all upcoming trips and waiting lists (moving waiting people up), and emailed about it?

**A.** They're switched off, not deleted, so they can't log in. Their places on future trips are freed and passed on to people waiting by the normal rules. They don't get an email about it.

**Q19.** When someone is removed or leaves, should their details and trip history be kept or erased, and after how long? Should past attendance lists be deleted automatically, and can a removed member be re-added with the same email?

**A.** Kept. The record is switched off, not deleted, and past trips still show them, because the club wants its trip history. How long to keep things and re-adding the same address I haven't thought about. Your call.

**Q20.** Is anyone under 18 or otherwise in need of extra protection, and do organisers need safety information at sign-up, such as an emergency contact or medical notes?

**A.** I haven't thought about that. Your call.

**Q21.** Might some trips restrict who can sign up, for example by paid-up membership, experience level or age?

**A.** I haven't thought about that. Your call.

**Q22.** Do you expect to charge for trips or take deposits at some point?

**A.** I haven't thought about that. Your call.

**Q23.** Can only people an organiser has added get a login link, with unknown or removed addresses seeing the same reply but getting no email, or should people be able to join the club themselves?

**A.** Only people an organiser has added. Nobody joins themselves, because open sign-up invites strangers on to trips. Asking for a link gives the same reply whether or not the address is a member, so nobody can find out who's in the club.

**Q24.** How long should an emailed login link stay valid, and should it stop working after one use or when a newer one is requested? Note that some email scanners open links and people reclick old emails.

**A.** Seven days, and it can be used more than once. Members open mail days late and click twice, and nothing here is worth stealing. Whether a newer link cancels an older one I haven't thought about. Your call.

**Q25.** How long should someone stay logged in before needing a new link, and do you need a logout or "sign me out everywhere" option for a lost phone?

**A.** 90 days. A logout option I haven't thought about. Your call.

**Q26.** Do you have an existing member list to load in one go, or will organisers add all 200 one at a time?

**A.** I haven't thought about that. Your call.

**Q27.** Should organisers be emailed when someone drops out or is promoted (always, or only close to the trip) or when an email fails, and if so all organisers or just the trip's creator?

**A.** I haven't thought about that. Your call.

**Q28.** Do organisers count towards a trip's places like anyone else when they go?

**A.** I haven't thought about that. Your call.

**Q29.** What time zone should times in emails and reminders be shown in (e.g. UK local time, including daylight saving changes)?

**A.** The club's own time zone, set once as `timezone` in the config, `Europe/London` if it isn't set. It applies to everything sent and shown, and times are written as 24-hour HH:MM. Everyone's in one place, so 9:00 must mean 9:00.

**Q30.** Do organisers need a history of who signed up, dropped out, removed members or changed or cancelled trips, and when, for disputes or reporting?

**A.** Yes. Anything an organiser does for someone else, or to a trip, is recorded with who and when, and organisers can read it at `GET /log`. When a member says "I never dropped out", someone has to be able to check.

**Q31.** Do organisers need to record who actually turned up, or should repeated late drop-outs or no-shows lead to a penalty or block?

**A.** I haven't thought about that. Your call.

**Q32.** Should members be able to update their own name, phone number and email address?

**A.** I haven't thought about that. Your call.

**Q33.** Should the trip list show only upcoming trips, or past and cancelled ones too?

**A.** Upcoming trips soonest first, with past ones left out unless asked for. Cancelled trips stay in the list marked `cancelled: true` so they don't just vanish.

**Q34.** Once a trip has started or been cancelled, should sign-ups, drop-outs and edits all be refused, and might you ever need to reopen a cancelled trip?

**A.** Once a trip has started, sign-ups and drop-outs are refused with a plain message that it has started. The record still shows the person as going. Edits after the start and reopening a cancelled trip I haven't thought about. Your call.

**Q35.** Besides reminders and changes, should members be emailed when first added, to confirm their own sign-ups and drop-outs, or when a new trip opens? Should they be able to choose which emails they receive?

**A.** I haven't thought about that. Your call.

**Q36.** Should emails to members ever include other members' names or contact details, or only information about the recipient and the trip?

**A.** I haven't thought about that. Your call.

**Q37.** Should repeated login-link requests for one address be limited (e.g. 3 per 15 minutes), so nobody can flood a member's inbox?

**A.** Yes. At most 3 links per address per hour, counting addresses that aren't members too. The reply stays the same either way.

**Q38.** If the server was down when a reminder was due, should it be sent on restart as long as the trip hasn't started, or skipped if very late?

**A.** Each reminder is sent exactly once, restart or not. So if it's due and hasn't gone, it goes out on restart.

**Q39.** Do you know which real email service you will use later, and do you expect to need other channels, such as text messages, in the next year or so?

**A.** We'll move to a mail service later, but I don't know which. So the way mail is sent has to be swappable by a setting, `MAIL_SENDER`, without touching the rest. Text messages I haven't thought about.

**Q40.** Will someone at the club need to edit the wording of emails without a programmer?

**A.** Yes. The secretary will want to reword them. Each kind of mail should be its own text file in a `templates/` folder.

**Q41.** What goes wrong most often with how you run sign-ups today that this service must put right?

**A.** An empty seat on a full trip is the worst of it, so a freed place has to reach someone who'll use it. Ask me about specifics.

**Q42.** If a single place frees up and the first person waiting has a guest, should the member be offered it alone, be passed over for the next person who fits, or should everyone wait until two places are free?

**A.** They're passed over for the next person who needs only one place, but they stay first in line and move up when two places are free. An empty seat is worse than a skipped turn.

**Q43.** If there isn't room for both a member and their guest, whether at sign-up or when adding a guest later, should the member take or keep a place while only the guest waits, or should both wait? And can a guest be added or removed without the member losing their own place or spot in the queue?

**A.** Both wait together, because a guest never waits alone. If a member tries to add a guest later on a full trip, which is a second `POST /trips/{id}/signup` with `guest_name`, it's refused with a plain message and their booking stays as it was. Removing a guest I haven't thought about. Your call.

**Q44.** In the last 24 hours, if people are still waiting and a place is free, is it reserved for those on the waiting list, or can a member who isn't on it sign up and take it?

**A.** I haven't thought about that. Your call.

**Q45.** Some members phone and may not see email, so should the organisers on a trip be emailed when news such as a promotion, a late free place or a late drop-out might need a phone call?

**A.** I haven't thought about that. Your call.

**Q46.** In the going list members see, how should a guest appear: by name like a member, only as "Mary O. + guest", or not at all?

**A.** I haven't thought about that. Your call.

**Q47.** Might a member ever need to be left off the going list that other members see (for example because of a harassment concern), while organisers still see them?

**A.** I haven't thought about that. Your call.

**Q48.** Trip mail replies go to the trip's contacts, so members would see those organisers' personal email addresses. Is that all right, or should only a shared club address ever be shown?

**A.** That's fine. They reply to emails and a person has to get it, so `reply_to` lists the trip's contacts. Only if none are left does it go to the `club_contact` address.

**Q49.** If a member asks for their personal details to be erased, should an organiser be able to remove their name, email and phone while keeping an anonymous entry in the trip history?

**A.** I haven't thought about that. Your call.

**Q50.** If an email can't be sent (mail service down or address rejected), how long should we keep retrying, and who at the club should be told if it still fails?

**A.** The action still goes through, because a sign-up mustn't be lost just because the mail is down. The failed mail is kept and organisers can see the list at `GET /mail/failures`. How long to retry I haven't thought about. Your call.

**Q51.** Do you run, or expect to run, different kinds of trip (say coach outings or overnight stays) that would need their own rules or extra details?

**A.** I haven't thought about that. Your call.

**Q52.** Is there anything the committee has already talked about adding in the next year or so, such as payments, weekends away or membership renewals?

**A.** I haven't thought about that. Your call.

**Q53.** Which rules do you think the committee is most likely to change its mind about, for example one guest per trip, the 24-hour late window or the reminder timing?

**A.** The numbers. They'll be argued about at the next committee meeting, so they all live in `DATA_DIR/config.json`, not in the code.

**Q54.** Who will run the server day to day, and if it stops or hits errors, how should they or an organiser find out?

**A.** I haven't thought about that. Your call.

**Q55.** What backups will the machine running this have, and if data had to be restored from yesterday's copy, is it acceptable that some recent sign-ups are lost and some emails go out twice?

**A.** I haven't thought about that. Your call.

# The plan a developer sent the client, and what the client said

**1.** 1. If a member tries to drop out close to the trip, I will allow it right up until the trip starts, with no cut-off for members. This is because a freed place can still be offered to someone waiting, and an empty seat is the worst outcome. I'm assuming you would rather have an honest late drop-out than a no-show.

**Client:** Fine.

**2.** 2. If an organiser signs someone up for a full trip, I will put that person on the waiting list instead of going over the limit. This is because the places number is the one thing that should decide how many go. I'm assuming organisers will raise the places number themselves when they want to squeeze someone in.

**Client:** Fine.

**3.** 3. If an organiser raises the places on a trip with people waiting, I will hand the new places to the waiting list by the usual rules, and in the last 24 hours I will email everyone waiting instead. This is because new places are the same as freed ones. I'm assuming organisers raise places mainly to fit more people in.

**Client:** Fine.

**4.** 4. If a trip is over-full and someone drops out, I will give nobody a place until the number going is below the places again. This is because the club wants an over-full trip sorted out by the organiser, not quietly by the tool. I'm assuming an organiser will decide how many to take.

**Client:** Fine.

**5.** 5. If a member with a guest drops out, I will remove both of them together. This is because the guest came on the member's booking. I'm assuming guests never come on their own.

**Client:** Fine.

**6.** 6. If a member wants to take their guest off but keep their own place, I will let them send a drop-out marked as guest only, and the freed place goes to the waiting list. This is because you left guest removal to me and a member should not lose their place for it. I'm assuming guests drop out more often than members do.

**Client:** Fine.

**7.** 7. If a member who is already going asks to add a guest and there is one free place, I will add the guest and email the member. This is because the guest takes a place like anyone else. I'm assuming members sometimes decide to bring someone after booking.

**Client:** Fine.

**8.** 8. If a member on the waiting list signs up again with a guest name, I will change their entry to need two places and keep their position. This is because they should not lose their turn for adding a guest. I'm assuming people change their minds while waiting.

**Client:** Fine.

**9.** 9. If a member signs up for a trip they are already on, I will answer with their current status and change nothing. This is because double clicks and slow phones are common. I'm assuming nobody wants a second email or a second place for repeating themselves.

**Client:** Fine.

**10.** 10. If a member drops out of a trip they are not on, I will reply that it worked and change nothing. This is because the result they wanted is already true. I'm assuming an extra click should never turn into an error message.

**Client:** Fine.

**11.** 11. If someone on the waiting list drops out, I will take them off and move everyone behind them up one position. This is because waiting list positions must stay in order with no gaps. I'm assuming people watch their position number.

**Client:** Fine.

**12.** 12. If a place frees up in the last 24 hours while people are waiting, I will keep that place for the waiting list, and a member who is not waiting will be put at the back of the list and can accept like anyone else. This is because the first to accept gets it, and a place nobody can use shouldn't sit empty. I'm assuming a late newcomer is better than an empty seat.

**Client:** Fine.

**13.** 13. If someone tries to accept a late place when none is free, or when they are not on the waiting list, I will refuse with a plain message saying so. This is because someone else may have been quicker. I'm assuming people will click the link in the email at different times.

**Client:** Fine.

**14.** 14. If someone waiting with a guest tries to accept a late place and only one place is free, I will refuse and tell them two are needed. This is because a guest never waits alone. I'm assuming they would rather be told than be split from their guest.

**Client:** Fine.

**15.** 15. If a place frees up on a trip with a late window, I will email everyone waiting each time one frees, and I will say how many places are free. This is because people need to know whether it is worth trying. I'm assuming a few extra emails are fine near the trip.

**Client:** Fine.

**16.** 16. If a member tries to sign up for a trip that has started or been cancelled, I will refuse with a plain message saying which. This is because the member should know why. I'm assuming the screens will show that message as it is.

**Client:** Fine.

**17.** 17. If an organiser tries to edit a trip that has started, I will refuse, and the same goes for a cancelled trip. This is because past trips are the club's history. I'm assuming mistakes in old trips are corrected by hand, not through the service.

**Client:** Fine.

**18.** 18. If an organiser tries to cancel a trip that is already cancelled or has started, I will refuse and send no second email. This is because nobody should get the same bad news twice. I'm assuming a started trip cannot be called off.

**Client:** Fine.

**19.** 19. If a cancelled trip is asked for, I will not let it be reopened. This is because you did not ask for it. I'm assuming an organiser will just make a new trip.

**Client:** Fine.

**20.** 20. If an organiser creates a trip with no title, with places below 1, or with a start in the past, I will refuse with a plain message. This is because those trips can never work. I'm assuming the screens will check too, but cannot be trusted to.

**Client:** Fine.

**21.** 21. If an organiser moves a trip's start time, I will let everyone keep their place and email everyone going and waiting the new time. This is because moving a trip should not cost anyone their seat. I'm assuming people can cope with a change and will phone if they cannot come.

**Client:** Fine.

**22.** 22. If a trip's start time moves after the reminder went out, I will send one new reminder at the new reminder time, or straight away if that time has passed. This is because the old reminder now has the wrong time. I'm assuming people act on the latest email.

**Client:** Fine.

**23.** 23. If an organiser changes only the title, I will email everyone going and waiting the new title. This is because people recognise trips by name. I'm assuming title changes are rare and worth knowing.

**Client:** Fine.

**24.** 24. If an organiser changes only the number of places, I will email only people who are given a place because of it. This is because the rest of the club does not care. I'm assuming nobody needs to know the capacity changed.

**Client:** Fine.

**25.** 25. If an organiser cancels a trip, I will include an optional reason in the email when they give one. This is because people ask why. I'm assuming organisers will often leave it out.

**Client:** Fine.

**26.** 26. If a trip is cancelled, I will send no reminder for it and no more late-place emails. This is because telling people to come to a cancelled trip would be wrong. I'm assuming cancellation is final.

**Client:** Fine.

**27.** 27. If a person no longer has a place when the reminder is due, I will send them nothing. This is because a reminder is only for people who are going. I'm assuming people who dropped out do not want to be nagged.

**Client:** Fine.

**28.** 28. If a member is promoted or signs up, drops out, or joins the waiting list, I will email them a short confirmation. This is because people should get an email when something changes for them. I'm assuming no one needs to opt out of these.

**Client:** Fine.

**29.** 29. If a new member is added, I will send no welcome email, and if a new trip is created, I will email nobody. This is because you asked only for emails about changes and reminders. I'm assuming members will be told by the organisers in person.

**Client:** Fine.

**30.** 30. If an email is written, I will put only the recipient's own details and the trip's title and time in it, never another member's name or phone. This is because phone numbers mustn't get around. I'm assuming nobody needs to see who else was promoted.

**Client:** Fine.

**31.** 31. If a member drops out within the last 24 hours, or a waiting member is given a place, I will email the trip's contacts with the person's name and phone number. This is because some members only answer the phone. I'm assuming contacts are the ones who ring people.

**Client:** Fine.

**32.** 32. If the contacts email lists are used, I will write them in the `reply_to` field of the mail file. This is because replies must go to a person. I'm assuming a sent email to the club's contact address is a last resort.

**Client:** Fine.

**33.** 33. If an organiser sets a trip's contacts to someone who is not an organiser, I will refuse. This is because replies should go to people who can act on them. I'm assuming organisers are the only people who handle trips.

**Client:** Fine.

**34.** 34. If a contact is removed from the club, I will take them off every trip's contacts. This is because a switched-off person cannot answer mail. I'm assuming the club contact then covers any trip with no contacts left.

**Client:** Fine.

**35.** 35. If an organiser goes on a trip, I will count them as one place like anyone else. This is because you didn't say otherwise. I'm assuming organisers expect to take their turn on a full trip.

**Client:** Fine.

**36.** 36. If an organiser asks to remove or demote an organiser, I will refuse when it would leave the club with none, and I will allow it otherwise, including the first one. This is because the club must never be left with no organiser. I'm assuming any organiser may be trusted with this.

**Client:** Fine.

**37.** 37. If an organiser removes a member who is waiting or going, I will drop them and their guest from every future trip and pass freed places on by the usual rules. This is because that is what removal means. I'm assuming the member has already been told in person.

**Client:** Fine.

**38.** 38. If a removed member is added again with the same address, I will switch their old record back on with the new name and phone, so their trip history stays joined up. This is because the club wants its history. I'm assuming it is the same person.

**Client:** Fine.

**39.** 39. If a removed member asks for a login link or uses an old one, I will refuse the link and end their sessions at once. This is because they are switched off. I'm assuming 90-day sessions should not keep working after removal.

**Client:** Don't refuse the link request in a way they can tell. Give the same reply as for anyone else and just send no email, so nobody can find out who is or was in the club. Ending their sessions is fine.

**40.** 40. If an organiser adds the first organiser from `ORGANISER_EMAIL`, I will give them a name taken from before the @ and no phone, and let any organiser correct it later. This is because the first start has nothing else to go on. I'm assuming they will fix the name soon.

**Client:** Fine.

**41.** 41. If a member's name, phone or email has to change, I will let only organisers do it, and an email already used by another member is refused. This is because members editing their own details was not asked for. I'm assuming organisers hear about changes by phone or in person.

**Client:** Fine.

**42.** 42. If someone asks for a login link several times, I will leave older links working until their seven days end. This is because people click old emails. I'm assuming nobody is harmed by two live links.

**Client:** Fine.

**43.** 43. If someone asks for a fourth link in an hour, I will give the same reply and send no email. This is because the reply must not reveal anything. I'm assuming the limit counts every request, not just the ones that got mail.

**Client:** Fine.

**44.** 44. If a member wants to sign out, I will let them end their own session with a logout call. This is because a borrowed or lost phone needs a way out. I'm assuming signing out everywhere is not needed yet.

**Client:** Fine.

**45.** 45. If someone uses an expired or unknown login link or session, I will refuse with a plain message to ask for a new link. This is because that is the only way back in. I'm assuming people can find the request screen.

**Client:** Fine.

**46.** 46. If an ordinary member tries an organiser's call, or tries to use `member_id` for someone else, I will refuse with a plain message. This is because only organisers act for others. I'm assuming the screens will hide those buttons anyway.

**Client:** Fine.

**47.** 47. If a member who has a place views a trip, I will show the other people going as first name and initial, and a guest as "Mary O. + guest" without the guest's name. This is because guests did not get a rule from you and shouldn't be named to the club. I'm assuming organisers see the guest's full name.

**Client:** Fine.

**48.** 48. If a member's name is only one word, I will show it as it is, and if it has several words, I will show the first name and the last word's initial. This is because the format needs something to work with. I'm assuming most names have two or three words.

**Client:** Fine.

**49.** 49. If a member views a trip, I will show their own status and waiting position, and if they are not going, only the number of places taken. This is because they need to know where they stand without seeing names. I'm assuming waiting members are fine with seeing no names.

**Client:** Fine.

**50.** 50. If the trip list is asked for, I will leave out past trips unless the call adds `include_past=true`, and put cancelled upcoming trips in with `cancelled: true`. This is because past trips are noise for most people. I'm assuming the screens will add past trips when they need them.

**Client:** Fine.

**51.** 51. If a trip's details are asked for, I will send only title, start, places and who is going, with no meeting point or description. This is because you didn't ask for more yet. I'm assuming every trip is the same kind and extra details can be added later.

**Client:** Fine.

**52.** 52. If anyone signs up, I will apply no limit on how many trips they can be on and allow overlapping trips. This is because you gave no rule. I'm assuming members can sort out clashes themselves.

**Client:** Fine.

**53.** 53. If members sign up, I will collect no age, emergency contact or health information, and apply no restrictions on who can join. This is because none was asked for. I'm assuming all members are adults who can join any trip.

**Client:** Fine.

**54.** 54. If someone wants their details erased, I will not offer that in the service for now, and removed members' details stay in the records. This is because the club wants its trip history. I'm assuming an erasure request is rare and would be handled by hand.

**Client:** Fine.

**55.** 55. If the club records are checked, I will log every sign-up, drop-out, promotion, member change and trip change in `GET /log` with who did it and when, including members' own actions. This is because "I never dropped out" needs an answer. I'm assuming only organisers may read it.

**Client:** Fine.

**56.** 56. If an email cannot be sent, I will keep it in the failures list and try again every ten minutes for three days, then stop and leave it listed. This is because you left retries to me. I'm assuming three days is longer than any trip's window matters.

**Client:** Fine.

**57.** 57. If an email template file is missing or broken, I will send built-in plain wording and note the problem in the server's error log. This is because a sign-up mustn't fail over wording. I'm assuming the secretary will make mistakes while editing.

**Client:** Fine.

**58.** 58. If the settings in `config.json` are missing or incomplete, I will create it or fill gaps with the numbers you gave and `club_contact` set to `ORGANISER_EMAIL`, and read it at start, so changes need a restart. This is because the committee will argue about numbers. I'm assuming a restart is easy for whoever runs it.

**Client:** Fine.

**59.** 59. If the server hits an error, I will write it to a log file in `DATA_DIR` and answer the caller with a plain failure message. This is because you have not named who watches it. I'm assuming whoever runs the machine will look at that file.

**Client:** Fine.

**60.** 60. If a copy of `DATA_DIR` is all that is backed up, I will save each change to disk before replying, so the folder alone is a full backup. This is because losing a sign-up is worse than a slow reply. I'm assuming a restored old copy may send some emails twice.

**Client:** Fine.
