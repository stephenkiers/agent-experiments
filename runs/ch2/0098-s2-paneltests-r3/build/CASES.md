# Worked examples a developer sent the client, and what the client said

**Example 1.** Ben's Lake Walk on 20 May is full, and only Priya and her guest Sam are waiting when one place frees on 10 May at 14:00. Priya is emailed that one place is hers alone if she accepts by 11 May 14:00. If she accepts, she is going, Sam is removed from the booking and is not kept waiting for a second place, and Priya gets an email saying so.

**Client:** Fine.

**Example 2.** One place is free on the 20 May trip and the pairs waiting are Priya then Tom. Priya is offered it on 10 May at 14:00 and does nothing, so at 14:00 on 11 May Tom is emailed the same offer with 24 hours to take it. Priya stays first in the queue with her guest and gets no further email about that offer.

**Client:** Fine.

**Example 3.** Priya and then Tom, each with a guest, have both let the offer of one free place run out, and it is still more than 24 hours before the trip. Alice, who isn't waiting, signs up alone and gets the place at once with a confirmation email. Priya and Tom keep their spots in the queue.

**Client:** Fine.

**Example 4.** Priya, waiting with a guest, is holding an offer of one place until 11 May 14:00. At 18:00 on 10 May Alice signs up alone and is told she is waiting. If Priya lets the offer run out, Alice gets the place at 14:00 on 11 May and is emailed, even if other pairs ahead of her haven't been offered it yet.

**Client:** Fine.

**Example 5.** The queue for a full trip is Priya with a guest, then Alice on her own, and one place frees a week before the trip. Alice gets it straight away and is emailed. Priya is not offered it first and stays at the head of the queue with her guest.

**Client:** Fine.

**Example 6.** Priya, waiting with a guest, is holding an offer of one place when a second place frees. Priya and her guest are both moved to going at once, without having to accept, and Priya is emailed that they both have places. The earlier deadline no longer matters.

**Client:** Fine.

**Example 7.** The trip starts on 20 May at 10:00, and on 18 May at 20:00 Priya is offered one place without her guest, which would normally last until 19 May 20:00. At 10:00 on 19 May the last 24 hours begin and her hold ends. Everyone waiting is emailed that the place is open and the first to accept gets it.

**Client:** Fine.

**Example 8.** It is 6 hours before the trip, one place is free, and Priya is waiting with her guest Sam. Priya is emailed with everyone else waiting, and the email says that accepting now means going without Sam. If she accepts first, she gets the place and Sam is removed from the booking.

**Client:** Fine.

**Example 9.** A trip has 10 places with 9 taken and nobody waiting, and Carol signs up with her guest Dan a week ahead. Both go on the waiting list together. Carol is then emailed an offer of the one free place for herself alone, open for 24 hours, and until then nobody else can take it.

**Client:** Fine.

**Example 10.** Priya lets an offer of one place run out, and Alice then signs up and takes it. Three days later another single place frees, with only pairs waiting and Priya still first. Priya is offered this new place too, with a fresh 24 hours.

**Client:** Fine.

**Example 11.** Priya, waiting with her guest, is holding an offer of one place and removes her guest instead of accepting. She is moved straight to going. She gets one email saying her guest has been removed and she has a place.

**Client:** Fine.

**Example 12.** Priya is holding an offer of one place and drops out of the trip altogether. She gets a drop-out confirmation, and the place is offered straight away to the next pair, Tom and his guest, with a full 24 hours. If Priya signs up again she joins the back of the queue.

**Client:** Fine.

**Example 13.** Priya is holding an offer of one place when an organiser reduces the trip's places so that it is no longer free. The offer is withdrawn and Priya is emailed that the place is no longer available. She stays first in the queue, and if she tries to accept she is refused with a plain message.

**Client:** Fine.

**Example 14.** Ben has a place on a full trip with 10 places, and Priya and her guest are waiting. Ben tries to add a guest while one place is free but being held for Priya. He is refused with a message that no place is free for a guest, and his own booking is unchanged.

**Client:** Fine.

**Example 15.** The offer email to Priya cannot be sent because the mail service is down from 14:00 to 20:00. Her deadline stays at 14:00 the next day, counted from when the offer was made, and the email is retried and shows that deadline. Organisers see it at GET /mail/failures only if it never gets through.

**Client:** Fine.

**Example 16.** The server is off from before Priya's offer expires on 11 May at 14:00 until 12 May at 09:00, with the trip still a week away. On restart her offer is closed, and the next pair is emailed an offer with a full 24 hours from 09:00 on 12 May. Priya keeps her spot in the queue.

**Client:** Fine.

**Example 17.** On the first day, the secretary adds 200 members one at a time. Each gets a welcome email straight away saying they've been added and how to ask for a login link. The welcome email has no login link in it.

**Client:** Fine.

**Example 18.** The service starts for the first time with ORGANISER_EMAIL set to jo@example.org. Jo exists as an organiser with the name "Organiser" and no phone number, and no email is sent until Jo asks for a login link. Jo can then correct the name.

**Client:** Fine.

**Example 19.** On the first day, an organiser enters a trip that starts tomorrow and signs up 12 people who had already booked by phone. Each gets an email confirming the place and, straight away, a reminder with the trip time and how to drop out. That is two emails each.

**Client:** Fine.

**Example 20.** A full trip on 20 May at 10:00 is moved on 19 May at 15:00 to 27 May at 10:00, with one place freed earlier that day still unclaimed. Now that the trip is more than 24 hours off, the first person waiting gets that place automatically. Everyone going or waiting is emailed the old and new times, and the promoted person is also told they have a place.

**Client:** Fine.

**Example 21.** A trip on 30 May is brought forward on 10 May at 12:00 to 11 May at 10:00. Everyone going or waiting is emailed the old and new times, and those going also get the reminder straight away. From then on the last-24-hours rule applies as soon as 10:00 on 10 May has passed, so freed places are offered to all to accept.

**Client:** Fine.

**Example 22.** Priya is holding an offer of one place until 11 May 14:00 when the organiser moves the trip from 20 May to 27 May. Her offer and deadline stay as they were. Her email about the new time also reminds her that the offer is open until 11 May 14:00.

**Client:** Fine.

**Example 23.** An organiser changes a member's email from ann@old.example to ann@new.example because the old one was typed wrongly. Login links already sent to the old address stop working and anyone logged in through them is logged out. Nothing is emailed to either address about the change, and future mail goes to the new one.

**Client:** Fine.

**Example 24.** Tom's promotion email fails at first, and Tom drops out before it can be retried. The old promotion email is dropped and never sent. Tom gets only the email confirming the drop-out.

**Client:** Fine.

**Example 25.** The committee changes reminder_days from 2 to 3 and the server is restarted on 17 May at 12:00. A trip on 20 May whose reminder is now overdue sends it at once to everyone with a place. People who already had a reminder for another trip don't get a second one.

**Client:** Fine.

**Example 26.** The server is off from the day before a reminder is due until after the trip has started. On restart no reminder is sent for that trip, and no place on it is offered to anyone. It appears only when past trips are asked for.

**Client:** Fine.

**Example 27.** Dan asks to be erased after being removed, and an organiser wipes Dan's details. Old trip lists, GET /log entries and the failed-mail list then show "Former member" with no email or phone. The files already written to the outbox are left as they are.

**Client:** Fine.

**Example 28.** Ann, who has a place and a guest, is removed from the club 5 hours before the trip. Ann and the guest come off the trip, the trip's contacts are emailed that two places are free, and everyone waiting is emailed to accept. Ann gets no email.

**Client:** Fine.

**Example 29.** An organiser raises a full trip from 10 to 11 places a week ahead, and only pairs are waiting. The first pair's member is offered the new place alone for 24 hours. The organiser raising it to 12 instead would have moved the member and guest up together.

**Client:** Fine.

**Example 30.** Mary O'Neill has a place and is marked as hidden. Ben, who also has a place, sees 8 going but only the other 7 entries in the list. Mary still sees the others, and does not see herself in the list.

**Client:** Fine.

**Example 31.** An organiser makes a mistake and enters a trip for 20 May when it should be 27 May, and notices on 21 May. The trip can no longer be edited or cancelled, so the organiser creates a new trip for 27 May. Members have to sign up again, and nobody is emailed automatically.

**Client:** Fine.
