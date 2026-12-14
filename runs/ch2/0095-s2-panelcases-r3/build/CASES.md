# Worked examples a developer sent the client, and what the client said

**Example 1.** Saturday's walk is full (12 places). Priya, waiting first with a guest, has been passed over because only one place is free, and nobody else is waiting. Four days before, Tom, who isn't on the list, signs up alone and gets the place straight away; Priya gets no email and is still first in line for two places.

**Client:** No. With one place free and only Priya's pair waiting, the place is offered to Priya first. She has `claim_hours` (24 unless changed) to take it without her guest through `POST /trips/{id}/accept`, and nobody else, Tom included, can take it while her offer is held. If she doesn't claim it, it passes to the next person.

**Example 2.** The walk on 20 May has one free place, and the only person waiting is Priya with guest Sam. Dan, who already has a place, adds guest Jo four days before. Dan is allowed to, Jo takes the free place, Dan is emailed "Jo is now coming with you on 20 May", and Priya stays first in line.

**Client:** No. With one place free and only Priya's pair waiting, that place is already offered to Priya for `claim_hours`, and nobody else can take it while her offer is held. Dan can't add Jo into it unless Priya lets the offer lapse.

**Example 3.** It is 6 hours before a full walk. Priya (waiting with guest Sam) and Lee (waiting alone) are both emailed when one place frees up. Priya tries to accept first and is refused with "There is only one place and you need two"; Priya does not get to go without Sam, both stay waiting, and Lee can still accept.

**Client:** Fine.

**Example 4.** Six hours before a walk, one person drops out and Ana, Ben and Cat are each emailed "A place is free, the first to accept gets it". An hour later, before anyone accepts, a second person drops out. All three are emailed again, now saying two places are free.

**Client:** Fine.

**Example 5.** The walk on 20 May is moved to 27 May while it is 10 hours away, with one free place that nobody has accepted and Ana first in the queue. Because the walk is now more than 24 hours off, Ana is given the place automatically. Ana gets one email with the new time and one saying they now have a place, and the others waiting get the new time.

**Client:** Fine.

**Example 6.** A full walk with Ana waiting is moved from next week to 18 hours from now, and then someone drops out. The freed place is not given to Ana automatically: everyone waiting is emailed to accept it, because the last-24-hours rule follows the new time.

**Client:** Fine.

**Example 7.** Ben got a reminder on Thursday for Saturday's 10:00 walk. On Friday at 15:00 the organiser moves it to Sunday 10:00, when the new reminder time (Friday 09:00) has already passed. Ben immediately gets two emails: "The walk has moved to Sunday 10:00" and a fresh reminder for Sunday.

**Client:** Fine.

**Example 8.** Saturday's walk has 12 places but 14 people going, because the organiser reduced the places, and Ana is waiting. One of the 14 drops out. Ana is not moved up and nobody is emailed an offer, because 13 people are still on a 12-place walk; Ana moves up only when fewer than 12 are going.

**Client:** Fine.

**Example 9.** Priya and guest Sam are first on the waiting list, and one place is free that nobody else can use. Priya removes Sam. Priya gets the place at once (more than 24 hours before the walk) and is emailed "You now have a place; Sam is no longer booked".

**Client:** Fine.

**Example 10.** Five hours before a full walk, Dan keeps their own place but removes guest Jo. Everyone waiting is emailed that a place is free, and the walk's contacts are emailed "Dan's guest has dropped out" with Dan's phone number.

**Client:** Fine.

**Example 11.** Lee is waiting second for a full walk and drops out 3 hours before it starts. Lee gets a confirmation email, but the walk's contacts are not emailed because no place was freed.

**Client:** Fine.

**Example 12.** Six hours before a walk, the organiser switches off Dan, who had a place and was bringing Jo. Dan is logged out, gets no email, and both places are offered to everyone waiting. The walk's contacts are emailed that Dan and Jo have been taken off, with Dan's phone number.

**Client:** Fine.

**Example 13.** Ana's offer of a last-minute place is still open when the walk starts at 10:00. Ana tries to accept at 10:05 and is refused with "This walk has already started". People still on the waiting list are not sent any "you didn't get a place" email.

**Client:** Fine.

**Example 14.** Eve joins a walk at 16:00 on Friday that starts at 10:00 on Saturday, after the reminder time. Eve gets two emails at once: "You have a place" and the reminder, which says how to drop out.

**Client:** Fine.

**Example 15.** Ben got the reminder, drops out on Friday, and signs up again an hour later while there is still room. Ben gets the drop-out and sign-up confirmations but no second reminder; if Ben had first had only a waiting-list spot before the reminder time and got a place now, the reminder would be sent.

**Client:** Fine.

**Example 16.** Dan is going with guest Jo and presses sign up again, this time giving the guest name "Joe Bloggs" instead of "Jo". The guest's name is changed, no extra place is taken, and Dan is emailed the new guest name. Pressing sign up twice with nothing changed just shows Dan their current status and sends no second email.

**Client:** Fine.

**Example 17.** Priya is emailed "You now have a place" while the mail service is down, then drops out an hour later before it has gone. When mail comes back, the out-of-date "You now have a place" email is thrown away and only the drop-out confirmation is sent.

**Client:** Fine.

**Example 18.** The mail service is down when Tom asks for a login link and when Saturday's reminders are due. Tom still sees the usual "check your email" reply, and the service keeps retrying each email for 24 hours, though never sending a reminder after the walk has started. Anything still unsent appears to organisers in the failures list with the address, subject and reason, but without the login link itself.

**Client:** Fine.

**Example 19.** On the first day the only account is chair@club.org, the organiser's address given at setup. The chair asks for a link, logs in, and can add members and walks straight away, before filling in a name. Until they do, their email address is shown wherever an organiser would see their name, and other members see them as "Organiser".

**Client:** Fine.

**Example 20.** On the first day the organiser adds a walk and signs up the 12 people already on the paper list, one by one. Each of the 12 gets a "You have been signed up by Margaret Hill" style email without Margaret's name in it: it reads "An organiser has signed you up for Hill Walk, 20 May 10:00". If the walk is less than 2 days away, each also gets the reminder.

**Client:** Fine.

**Example 21.** A month after setup, whoever runs the server changes the first-organiser address setting from chair@club.org to secretary@club.org and restarts. Nothing changes: no new organiser is created and the chair stays an organiser, because the setting is only used on the very first start.

**Client:** Fine.

**Example 22.** An organiser corrects Tom's email from tom@old.com to tom@new.com. Login links already sent to tom@old.com stop working, Tom's bookings stay, and phones already logged in stay logged in. Future emails go only to tom@new.com, and no email announces the change.

**Client:** Fine.

**Example 23.** Ana is switched off and later added again with the same email but a new phone number. Ana's old record and history come back with the new name and phone as typed, their old places are not restored, and old login links and logged-in phones do not start working again.

**Client:** Fine.

**Example 24.** Tom is switched off and asks to be erased, and an organiser erases them. Past walks and the organisers' record of who did what now show "Former member", including guests Tom brought, who show as "Guest". Any unsent emails to Tom are deleted, and tom@example.com can be added again as a brand new member.

**Client:** Fine.

**Example 25.** Margaret is the only contact for Saturday's walk and is switched off. Emails about that walk now have replies going to the club contact address, and last-24-hours drop-out notices go to that address too, so someone still hears about them.

**Client:** Fine.

**Example 26.** Tom asks for a login link at 10:00, 10:10, 10:20 and 10:30. Tom receives three emails, all of which work, and the fourth request shows the same reply but sends nothing. At 11:01 Tom can get another.

**Client:** Fine.

**Example 27.** A full walk has a queue of Priya with guest (first) and Lee (second). Lee opens the walk and sees "waiting, position 2", even though a single free place would go to Lee. When that happens Lee is emailed that they have a place, and Priya moves nowhere and gets no email.

**Client:** Fine.

**Example 28.** An organiser raises a walk from 12 places to 15 four days before, with a queue of Ana with guest, Ben alone, and Cat with guest. Ana and guest and Ben are given places and emailed; Cat and guest stay waiting and are now first.

**Client:** Fine.

**Example 29.** Margaret, an organiser, moves Saturday's walk from 10:00 to 11:00 and later signs Tom up. The organisers' record shows "Margaret Hill, 14 May 18:02, changed Hill Walk start from 15 May 10:00 to 11:00" and "Margaret Hill, 14 May 18:05, signed up Tom Reed". Only organisers can read it.

**Client:** In `GET /log`, each entry gives `by` and `member` as email addresses, not names. Each entry also has `at`, `action` and `trip_id`. The rest is fine, and only organisers can read it.

**Example 30.** Saturday's walk is cancelled on Wednesday. Everyone with a place or waiting is emailed "Hill Walk on Saturday 15 May 10:00 is cancelled", including organisers who were signed up. No reminder follows, and the walk stays in the list marked cancelled until its date passes, after which it appears only with past walks.

**Client:** Fine.

**Example 31.** Ben has a place with guest Jo Smith, and Mary O'Brien has a place too. Ben's reminder says the walk's title, date and time, that Jo is coming, and "If you can't come, please drop out in the club app, or reply to this email". It does not mention Mary or anyone else, and replies go to the walk's contacts.

**Client:** Fine.

**Example 32.** On Sunday 28 March 2027 the clocks go forward. A walk that day at 10:00 club time is shown as 10:00 everywhere, and its reminder goes on Friday 26 March at 09:00 club time.

**Client:** Fine.
