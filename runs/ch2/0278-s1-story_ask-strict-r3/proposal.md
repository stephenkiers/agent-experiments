# The proposal, as the client read it

## Round 1: the walkthrough

1. When a member asks for a login link with an email address the club knows, that member gets an email with the subject 'Your login link for the walking club' and a link like https://club.example/login?token=k3J9xQ.
2. When someone who is not a member asks for a login link, that person gets the same 200 reply as a member and no email is sent, so nobody can find out who belongs to the club.
3. A login link works once and for 15 minutes, and when a used or expired link is opened the reply is 400 with the message 'This login link has expired or was already used. Please request a new one.'
4. After logging in, a member stays logged in for 30 days and then has to ask for a new link.
5. Each email address can ask for at most 5 login links per hour, and the sixth request gets 429 with the message 'Too many login requests. Try again in an hour.'
6. When an organiser adds a member, that member immediately gets an email with the subject 'Welcome to the walking club' and a login link.
7. Member email addresses are unique ignoring capital letters, so adding 'Anna@x.org' when 'anna@x.org' exists gets 409 with 'A member with this email already exists', and the address of a removed member can be added again.
8. An organiser can make another organiser by adding a member with organiser set to true, and there is no way to demote an organiser yet.
9. An organiser cannot remove themselves, and the attempt gets 409 with 'Organisers cannot remove themselves', which also means the last organiser can never be removed.
10. Members cannot change their own name, phone or email, so a member who needs a change asks an organiser, and no endpoint for this exists yet.
11. An organiser creates a trip with exactly three details, for example 'Ridge Walk', starting 2027-05-01T08:00:00Z, with 12 places, and no description or other fields exist yet.
12. The trip list shows every trip, past and upcoming, and a cancelled trip stays in it with cancelled set to true.
13. Each trip shows the logged-in member's own status as my_status, which is 'going', 'waiting' with a position such as 2, or 'none', and there is no separate 'my signups' list.
14. Regular members see only counts such as 9 of 12 places taken, while names and phone numbers of those going and waiting are shown to organisers only, and email addresses are never shown on a trip.
15. When a member signs up for a trip with a free place, the member is going at once and gets an email with the subject 'You are going on Ridge Walk'.
16. When a member signs up for a full trip, the member goes on the waiting list at the next position and gets an email with the subject 'You are on the waiting list for Ridge Walk (position 2)'.
17. When a member signs up while already going or waiting, or drops out while not signed up, the reply is 200 with the current status, nothing changes and no email is sent.
18. When a member signs up or drops out of a trip that has already started or been cancelled, the reply is 409 with 'This trip has already started' or 'This trip has been cancelled', and there is no earlier signup deadline.
19. When a going member drops out of a full trip, the first person waiting is moved to going straight away without having to confirm, and gets an email with the subject 'A place has opened up: you are going on Ridge Walk'.
20. Promotion is strictly first come, first served, with no priority for any member and no limit on trips per member for now.
21. When a member drops out close to the start, it is handled like any other dropout, and organisers get no email about signups, dropouts or full trips because only members receive emails.
22. An organiser cannot sign a member up or drop them out on their behalf, and every member acts only for themselves.
23. When an organiser raises the places on a trip, the people waiting are moved to going in order until the new places are full, and each gets the same 'A place has opened up' email.
24. When an organiser lowers the places below the number already going, such as to 8 when 12 are going, the change is refused with 409 and 'Places cannot be fewer than the 12 people already going'.
25. When an organiser changes a trip's title or start time, everyone going and waiting gets an email with the subject 'Ridge Walk has changed' stating the new title and time.
26. The reminder goes out 24 hours before the trip starts, only to members who are going, with the subject 'Reminder: Ridge Walk starts tomorrow'.
27. When an organiser changes a trip's start time, the reminder moves to 24 hours before the new time and is sent again even if the earlier one was already sent.
28. When a trip is created, moved or reached by the clock inside the 24-hour window and has not started, everyone going gets the reminder immediately, once.
29. A member who gets a place inside the 24-hour window, by signing up or by promotion, gets only the signup or promotion email and no separate reminder.
30. When an organiser cancels a trip, everyone going and waiting gets an email with the subject 'Ridge Walk has been cancelled'.
31. When an organiser removes a member, that member's signups on future trips are cancelled with waiting people promoted, their logins stop working at once, and they get an email with the subject 'Your membership of the walking club has ended'.
32. When a member is removed, their email address and phone number are erased and only their name stays on past trips for the club's history.

## Round 1: how it is built

33. All members, trips, signups, login tokens, sessions and reminder records are kept in JSON files under DATA_DIR behind one storage module, each file written to a temporary file and renamed so a crash never leaves half-written data, and trip records can take extra fields later.
34. People are identified by a random session token sent as a Bearer header, the first organiser is created from ORGANISER_EMAIL at first start, login tokens and sessions are stored only as SHA-256 hashes, and data files are readable only by the server's user (mode 0600).
35. Every email is sent through one send function that writes an outbox file with to, subject, body and kind, so it can later be swapped for SMTP, the wording is fixed text in one code file, and emails contain only the trip title, time and the recipient's own status.
36. A background thread checks every second, reading now.txt afresh, and records each sent reminder per member and trip in storage before writing the email, so a restart never sends one twice.
37. Settings are environment variables with these defaults: LOGIN_LINK_MINUTES=15, SESSION_DAYS=30, REMINDER_HOURS=24 and LOGIN_LIMIT_PER_HOUR=5.
38. Requests are validated so that email must look like an address, name is 1 to 100 characters, phone is optional up to 30 characters of digits, spaces and +, and a body over 10 KB gets 413.
39. Every email sent and every error is appended to DATA_DIR/server.log, and the outbox is never cleaned automatically.
40. Automated tests cover login link expiry and reuse, the waiting list with promotion, places raised and lowered, reminders with the clock moved, permissions, and a restart in the middle.

## Round 2: the walkthrough

41. When a place frees up on a trip that starts in under 24 hours, every member waiting on that trip is emailed with the subject 'A place is free on Ridge Walk: accept it now', and the first of them to call POST /trips/{id}/accept while logged in gets the place.
42. When a waiting member accepts after the place has already been taken, the reply is 409 with 'Sorry, that place has already been taken' and that member keeps their position on the waiting list.
43. When nobody accepts an offer within 6 hours, everyone still waiting is sent the same offer email once more, and after that the offer stays open until the trip starts, when an unclaimed place stays empty.
44. When a trip starts in under 24 hours, has a free place and nobody is waiting, a member who signs up is going straight away.
45. When an organiser raises the places on a trip that starts in under 24 hours, everyone waiting gets the offer email instead of being moved up automatically.
46. When an organiser signs a member up or drops them out with member_id, the normal rules apply, the member's email says 'A club organiser has signed you up for Ridge Walk' or 'A club organiser has dropped you out of Ridge Walk', and a removed member gets 409 with 'This member has been removed'.
47. When an organiser cancels a trip, any open offers are withdrawn and no reminder is sent for it.
48. When a member has been removed, organisers still see that member's full name and phone number on past trips, while the member is hidden from the member list and cannot sign up.
49. When an organiser creates a trip, the title is 1 to 100 characters, places is a whole number from 1 to 500, a start time in the past gets 400 with 'The start time must be in the future', and cancelling a trip that has started or is already cancelled gets 409.

## Round 2: how it is built

50. When config.json is missing or a key is absent, the defaults are timezone 'Europe/London', reminder_days 2, reminder_hour 9, late_window_hours 24, claim_hours 6 and club_contact 'committee@club.example', a bad value falls back to its default with a line in server.log, and the file is re-read on every use.
51. The keys guest_limit and empty_place_alert_hours are accepted in config.json and ignored in this first version, so guests and empty-place alerts are left out.
52. Trip contacts must be active organisers and the list cannot be empty, reply_to is a list of the contacts' email addresses, and a removed contact is replaced by club_contact in that list.
53. Each POST /login creates a new session, POST /logout ends that session, and the server listens only on 127.0.0.1 and relies on a front end for HTTPS.
54. When sending mail fails, the action that triggered it still succeeds, the failure is logged with the member id only, and the mail is not retried.
55. When the server restarts, any reminder or offer reminder that came due while it was down is sent at once as long as the trip has not started.

## Round 3: the walkthrough

56. When a member's name, phone or email is wrong, or a removed member comes back, an organiser corrects the details with PATCH /members/{id} or brings the member back with POST /members/{id}/reactivate, and members still cannot edit their own details and organisers still cannot be demoted.
57. When a former member asks to be forgotten, an organiser calls POST /members/{id}/erase on that removed member, which deletes their email address and phone number, changes their name to 'Former member' on every trip, and keeps the trip history.
58. Members get every email about their own trips and cannot opt out, and the club contacts members by email only, with no SMS or WhatsApp.

## Round 3: how it is built

59. Whoever the committee names to run the server edits DATA_DIR/config.json and the files in templates/, and a change to config.json takes effect when that person restarts the server, while the template files are re-read each time a mail is sent so rewording needs no restart.
60. The club's own machine runs the server under a volunteer, who backs up by copying the whole DATA_DIR folder every night at 03:00 into a dated folder, and restores or moves to a new machine by stopping the server, copying the folder back and starting it again, which works because every file is written whole before it is renamed into place.
61. The server answers browser preflight requests and allows cross-origin calls only from the addresses in the config.json key allowed_origins, which defaults to ["https://club.example"].
62. An organiser imports the current members by sending a CSV with the columns email,name,phone to POST /members/import, which sends no welcome mail so each member asks for their own login link, and exports members, trips and signups as JSON from GET /export.
63. The service serves one club per server with one DATA_DIR, and a second club runs its own copy with its own port and folder.

## Round 4: the walkthrough

64. Every refused call gets a JSON body shaped like {"error": "message"}, and the messages quoted below are the exact wording.
65. When a login link is unknown, older than 7 days, or belongs to a member who has since been removed, POST /login replies 400 with 'This login link is not valid. Please request a new one.'
66. When a login request comes with capital letters or spaces around the address, such as ' Anna@X.org ', the club looks the member up as 'anna@x.org'.
67. When a call arrives with no session, an unknown session, a session older than 90 days, or the session of a removed member, the reply is 401 with 'Please log in again.'
68. When a member calls something only organisers may do, the reply is 403 with 'Only club organisers can do this'.
69. When a trip or member number does not exist, the reply is 404 with 'No such trip' or 'No such member'.
70. When a request body is not valid JSON, the reply is 400 with 'The request body is not valid JSON'.
71. When a field is wrong, the reply is 400 naming the field, for example 'places must be a whole number from 1 to 500' or 'starts_at must look like 2027-05-01T08:00:00Z'.
72. When an organiser asks GET /members, they see each member's id, name, email, phone and organiser flag in name order, with removed members left out unless they add ?removed=true.
73. When an organiser removes a member who is already removed, the reply is 200 and nothing changes.
74. When an organiser brings a removed member back with POST /members/{id}/reactivate, that member gets an email with the subject 'Welcome back to the walking club' and a new login link, and their old signups are not restored.
75. When an organiser reactivates a member whose email address now belongs to another active member, the reply is 409 with 'A member with this email already exists'.
76. When an organiser changes a member's email through PATCH /members/{id} to an address another member has, the reply is 409 with the same 'A member with this email already exists'.
77. When an organiser corrects a member's details, the member gets no email and stays logged in.
78. When an organiser calls POST /members/{id}/erase on a member who is still active, the reply is 409 with 'Only a removed member can be erased'.
79. When an organiser imports a CSV and some rows are wrong, the good rows are added and the reply is 200 like {"added": 41, "skipped": [{"line": 7, "reason": "email must look like name@example.org"}, {"line": 12, "reason": "A member with this email already exists"}]}.
80. When a member or organiser opens the trip list, they get upcoming trips soonest first, and a cancelled trip that has not started yet stays in the list with cancelled set to true.
81. When someone adds ?past=true to GET /trips, past trips are included as well, still in date order with the soonest first.
82. When an organiser who has not signed up looks at a trip, their own status shows as {"status": "none"}.
83. When a member who has a place looks at the others going, a member called 'Mary O'Brien' shows as 'Mary O.', and a member with a one-word name shows as just that word.
84. When a trip has a guest, the going list shows the guest as "Mary O.'s guest" to members, and shows the guest's full guest_name next to the member's details to organisers.
85. When a trip has 14 booked on 12 places after an organiser lowered them, the trip shows places_taken 14 and places 12, and every new sign-up goes on the waiting list.
86. When an organiser changes a trip that has started or been cancelled, the reply is 409 with 'This trip has already started' or 'This trip has been cancelled'.
87. When an organiser moves a trip's start time into the past, the reply is 400 with 'The start time must be in the future'.
88. When an organiser sets a trip's contacts to a member who is not an active organiser, the reply is 400 with 'Contacts must be active organisers', and an empty list is accepted.
89. When an organiser changes only the places or the contacts of a trip, no 'has changed' email is sent to anyone.
90. When a member signs up with {"guest_name": "Tom Brown"}, the guest name must be 1 to 100 characters and the booking takes 2 places.
91. When a member signs up with a guest and only one place is free, that member goes on the waiting list as a booking of two, and the reply is {"status": "waiting", "position": 3}.
92. When a booking of two reaches the front of the waiting list and only one place is free, it waits for a second place and nobody behind it is moved up past it.
93. When a member who is already going signs up again with a guest_name and two places are not needed because one is free, the guest is added, the reply is {"status": "going"}, and the member gets an email with the subject 'You and your guest are going on Ridge Walk'.
94. When a member who is already going signs up again with a guest_name and no place is free, the reply is 409 with 'There is no free place for your guest'.
95. When a going member who has a guest drops out, both places are freed together and the waiting list moves up for both.
96. When a member drops out of a trip, whether going or waiting, that member gets an email with the subject 'You have dropped out of Ridge Walk'.
97. When someone ahead on the waiting list leaves, everyone behind moves up one position without any email, and the next call shows the new position.
98. When a trip starts in under 24 hours and a place is open, a member who signs up goes to the end of the waiting list, sees status 'waiting', and also gets the offer email.
99. When an offer is open for a waiting member, that member's status on the trip reads {"status": "offered", "position": 2}.
100. When a place is offered inside the last 24 hours, the offer email goes only to waiting members whose booking fits the free places, so a booking of two is not offered a single place.
101. When a member calls POST /trips/{id}/accept and no place is free, the reply is 409 with 'There is no free place to accept'.
102. When a member who is not waiting on the trip calls POST /trips/{id}/accept, the reply is 409 with 'You are not on the waiting list for this trip'.
103. When one waiting member accepts an offer and gets the place, the other members who received the offer get no further email.
104. When the trip's empty place is still empty 6 hours before the start, each of the trip's contacts gets an email with the subject 'A place is still empty on Ridge Walk' stating the trip, its time and how many places are free.
105. Every email opens with 'Hello Anna,' using the member's first name and closes with 'The walking club'.
106. Every time in an email is written in club time, for example 'Saturday 1 May 2027, 09:00 (Europe/London)', while the HTTP replies keep UTC.
107. The login email has the subject 'Your login link for the walking club' and the body 'Hello Anna, here is your login link: https://club.example/login?token=k3J9xQ. It works for 7 days.'
108. The reminder email says 'Ridge Walk starts on Saturday 1 May 2027, 09:00 (Europe/London). If you can no longer come, please drop out as soon as you can so that someone waiting can have your place, or reply to this email and the trip contacts will do it for you.'
109. The offer email says 'A place is free on Ridge Walk, which starts on Saturday 1 May 2027, 09:00 (Europe/London). The first person to accept gets it. Log in and choose Accept.'
110. The cancellation email says 'Ridge Walk on Saturday 1 May 2027, 09:00 (Europe/London) has been cancelled. We are sorry. Reply to this email if you have any questions.'
111. When an organiser signs a member up or drops them out, the member's email also tells them 'Reply to this email if this is wrong.'
112. Every email's reply_to is the list of the trip's remaining contacts' addresses, for example ["anna@club.example"], and for mail without a trip, such as a login link, it is ["committee@club.example"].
113. When GET /mail/failures is called by an organiser, it lists every email that could not be written, each with to, subject, kind, body, the time it failed and the error text, and entries stay on the list for good.
114. When a member who is not an organiser calls GET /mail/failures, the reply is 403 with 'Only club organisers can do this'.
115. Each kind of mail has one file under templates/, such as templates/login.txt, templates/reminder.txt and templates/offer.txt, whose first line is 'Subject: ...' and whose remaining lines are the body.
116. A template can use the placeholders {name}, {title}, {starts_at}, {position} and {contacts}, and a placeholder the server does not know is a mistake.
117. When a template file is missing or uses an unknown placeholder, the server refuses to start and prints one line such as 'templates/offer.txt: unknown placeholder {place}'.
118. When a config.json value is bad, the server refuses to start and prints one line such as 'config.json: reminder_hour must be a whole number from 0 to 23, found "nine"'.
119. When an organiser calls GET /export, the file holds members, trips, signups with their order, guests, offers, reminder records, sessions, login links, the organiser log and failed mail, so everyone stays logged in on the new server.
120. Because the export holds login and session records, only organisers can call GET /export and the reply is 403 for anyone else.
121. When IMPORT_FILE is given and DATA_DIR already has data, the server refuses to start and prints 'DATA_DIR is not empty, so IMPORT_FILE was not loaded'.
122. When IMPORT_FILE is not a valid club export, the server refuses to start and prints 'IMPORT_FILE is not a valid club export'.
123. When an organiser does anything to members or trips, a line is added to the organiser log such as '2027-04-20T10:15:00Z Anna Lee signed Tom Brown up for Ridge Walk', and organisers read the log at GET /log, newest first.

## Round 5: how it is built

124. The committee's settings live in the file DATA_DIR/config.json, which the server reads once at start, and each key is named below with its default.
125. The config key timezone is a timezone name such as "Europe/London" and defaults to "Europe/London".
126. The config key reminder_days is a whole number from 0 to 30 and defaults to 2, and reminder_hour is a whole number from 0 to 23 and defaults to 9.
127. The config key late_window_hours is a whole number from 1 to 168 and defaults to 24, and claim_hours is a whole number from 1 to 168 and defaults to 24.
128. The config key guest_limit is 0 or 1 and defaults to 1, and empty_place_alert_hours is a whole number from 1 to 168 and defaults to 6.
129. The config key club_contact is an email address and defaults to "committee@club.example", and allowed_origins is a list of web addresses and defaults to ["https://club.example"].
130. The config key login_link_days is a whole number from 1 to 365 and defaults to 7, session_days is a whole number from 1 to 365 and defaults to 90, and login_limit_per_hour is a whole number from 1 to 100 and defaults to 3.
131. The only environment variables are PORT, DATA_DIR, ORGANISER_EMAIL, MAIL_SENDER and IMPORT_FILE, where MAIL_SENDER defaults to the module name "mail_outbox" and IMPORT_FILE defaults to not set.
132. The mail module named by MAIL_SENDER must offer send(message), where message is a dictionary with to, subject, body, kind and reply_to, and send signals a failed mail by raising any exception.
133. The default module mail_outbox writes each mail as DATA_DIR/outbox/00000001.json, with the number going up by one for every mail, holding to, subject, body, kind and reply_to.
134. The template files sit in the folder templates/ next to server.py and are named after the mail kind, for example templates/offer.txt.
135. The mail kinds are login, welcome, welcome_back, going, waiting, promoted, dropped, signed_up_by_organiser, dropped_by_organiser, changed, cancelled, reminder, offer, offer_taken and empty_place.
136. A template can also use the placeholders {login_link} and {free_places} in addition to the five already listed.
137. Each template ends with the line 'Kind regards,' followed by the line '{contacts}', which becomes the names of the trip's contacts joined with ' and ', or 'the walking club committee' when the mail has no trip or no contact is left.
138. The mail kind offer_taken has the subject 'The place on Ridge Walk has gone' and the body 'Hello Anna, the free place on Ridge Walk has been taken by someone else. You are still on the waiting list at position 2.'
139. A mail that failed to send is kept in mail_failures.json, and GET /mail/failures replies {"failures": [{"to", "subject", "kind", "body", "reply_to", "failed_at", "error"}]} with the oldest first.
140. All data is kept by one module, storage.py, in these files under DATA_DIR: members.json, trips.json, signups.json, offers.json, login_tokens.json, sessions.json, reminders.json, log.json and mail_failures.json.
141. Every member, trip and signup gets a whole-number id that starts at 1 for its kind and is never reused.
142. The server stores times in UTC, accepts any ISO 8601 time with an offset, and every reply shows times in club time as ISO 8601 with the offset, for example "2027-05-01T09:00:00+01:00".
143. A refused call gets a JSON body with exactly one field, {"message": "The number of places must be a whole number from 1 to 500."}, together with its 4xx status.
144. A path that does not exist gets 404 with 'That page could not be found.', and a method that is not allowed on a path gets 405 with 'That action is not available here.'
145. The reply to POST /login/request is always 200 {"message": "If that address belongs to a member, a login link is on its way."}, whether or not mail was sent.
146. A trip, wherever it is returned, also has cancelled (true or false), contacts (a list of member ids) and me, which is {"status": "going"}, {"status": "waiting", "position": 2}, {"status": "offered", "position": 2} or {"status": "none"}.
147. GET /trips replies {"trips": [...]} where each trip has the fields above and no going or waiting list.
148. GET /trips/{id} asked by a member who has a place has a going list of entries like {"name": "Mary O."}, and asked by a member without a place has no going field at all.
149. Each going and waiting entry that organisers see also has guest_name, which is the guest's full name or null.
150. The reply to a drop-out is 200 {"status": "none"}, and the reply to a successful accept is 200 {"status": "going"}.
151. GET /members replies {"members": [{"id", "name", "email", "phone", "organiser", "removed"}]} where removed is true or false.
152. POST /members/import takes the CSV as the request body with the header Content-Type: text/csv.
153. Each GET /log entry is {"at": "2027-04-20T11:15:00+01:00", "by": "anna@club.example", "action": "signup", "member": "tom@club.example", "trip_id": 4}, and member or trip_id is null when the action has none.
154. The log action words are member_added, member_changed, member_removed, member_reactivated, member_erased, members_imported, trip_created, trip_changed, trip_cancelled, signup and dropout.
155. When a member is erased, that member's address in every log entry is replaced by 'erased-' followed by the member's id.
156. GET /export replies with one JSON object {"format": "walking-club-export", "version": 1, "exported_at": "...", "data": {...}} where data holds one list for each data file named above.
157. The export does not include the outbox folder or server.log, because those are mail already sent and a record of what happened, not club data.
158. When IMPORT_FILE is valid and DATA_DIR is empty, the server writes every list from data into its files with the same ids before it starts listening.
159. The tests are in the folder tests/, use only unittest, run with python3 -m unittest discover tests, and each test starts the server on a fresh temporary DATA_DIR and moves the clock by rewriting now.txt.
160. The tests cover a login link used twice within 7 days and refused after 7 days, the silent fourth login request in an hour, and sessions at 90 days.
161. The tests cover the waiting list, promotion, guests, offers inside the last 24 hours, offer_taken mail, the empty-place alert, raising and lowering places, and reminders with the clock moved.
162. The tests cover organiser and member permissions, a failing MAIL_SENDER module, a bad config.json and template refusing to start, an export imported into a new server that comes back identical, and a restart in the middle of a reminder.

## Round 6: questions

163. When a member who is going with a guest wants to bring the guest back down to just themselves, without dropping out, should that be possible (for example, signing up again with guest_name set to null), and should the freed place go to the waiting list like any other?
164. When AUTH=header is on and the X-Member-Email address is unknown, belongs to a removed member, or is missing, should the call get the usual 401 'Please log in again.', or should something else happen, such as creating the member automatically?
