# The proposal, as the client read it

## Round 1: the walkthrough

1. Only an organiser can add a member, with their name, email and phone, and the club's first organiser, taken from ORGANISER_EMAIL, adds everyone else.
2. When an email address already belonging to a member is added again, in any capital letters, the organiser gets 409 {"error": "email_taken"} and nothing changes.
3. When anyone asks for a login link, the reply is always 200, and a login email is sent only if the address belongs to a current member.
4. When an unknown address or the address of a deleted member asks for a login link, the reply is still 200 and no email is sent, so outsiders cannot tell who is a member.
5. When the same email address asks for a login link a sixth time within one hour, the reply is 429 {"error": "too_many_requests"}, and each client address is limited to 20 requests per hour.
6. A login link such as https://club.example/login?token=abc123 can be used once and stops working 30 minutes after it was sent.
7. When a member asks for a new login link, every older unused link for that member stops working.
8. A member's session lasts 30 days, there is no log-out button for now, and deleting the member ends their session immediately.
9. GET /trips lists upcoming, past and cancelled trips alike, and each trip shows "cancelled": true or false and "my_status" for the person asking: "going", "waiting" with a "position", or null.
10. When an organiser creates or edits a trip with a blank title, fewer than 1 place, or a start time in the past, the reply is 400 {"error": "invalid_trip"} and nothing changes.
11. When a member signs up and a place is free, the reply is {"status": "going"} and the member gets an email titled "You're going on Ridge Walk".
12. When a member signs up for a full trip, the reply is {"status": "waiting", "position": 1} and the member gets an email saying "You are number 1 on the waiting list for Ridge Walk".
13. When a member who is already going or waiting signs up again, the reply is 200 with their current status and nothing changes.
14. When a member signs up for a trip that has started or been cancelled, the reply is 409 {"error": "trip_closed"}.
15. When a going member drops out, the member gets a confirmation email, and the first person waiting gets the place automatically and an email titled "A place has opened up on Ridge Walk: you're going".
16. When a member who is not signed up drops out, the reply is 200 and nothing changes.
17. When a member drops out of a trip that has already started, the reply is 409 {"error": "trip_closed"}, and before the start there is no cut-off.
18. When a member who dropped out signs up again, the member goes to the back of the waiting list, or gets a place at once if one is free.
19. There is no limit on how many trips one member joins, and trips that overlap in time are allowed.
20. When other people move up the waiting list because someone ahead of them left, no email is sent to those people.
21. When an organiser raises the places on a trip, the people waiting fill the new places in order and are each emailed that they are going.
22. When an organiser lowers the places below the number already going, everyone going keeps their place and only new sign-ups wait.
23. When an organiser changes a trip's start time, everyone going or waiting is emailed the new time, the reminder moves to the new time, and nobody receives more than one reminder for the trip.
24. When an organiser cancels a trip, everyone going or waiting is emailed "Ridge Walk has been cancelled", the trip stays in the list marked cancelled, and it can never be reinstated.
25. 24 hours before a trip starts, each member who is going gets one email of kind "reminder", and people on the waiting list get none.
26. When someone signs up or is promoted after that 24-hour moment but before the trip starts, that person gets the reminder straight away, and a trip created less than 24 hours ahead works the same way.
27. Organisers see the names and phone numbers of the people going and waiting, while ordinary members see only the number of places and how many are taken.
28. Organisers sign up for trips and join waiting lists exactly like members, and adding or removing another member on their behalf is not offered for now.
29. Emails mention only the trip's title and time and never the names or phones of other members.
30. When an organiser deletes a member, that member is removed from all upcoming trips, the people waiting are promoted and emailed, and the member's name and phone are erased, so past lists show "Former member".
31. The organiser flag is set only when a member is added, nobody is promoted or demoted afterwards, and an organiser cannot delete themselves, so the last organiser always remains; a member's details cannot be edited for now.

## Round 1: how it is built

32. All members, trips, sign-ups, sessions, login tokens and sent reminders are kept in one file, DATA_DIR/state.json, written safely in one step, so everything survives a restart, and the file is readable only by the server's user (mode 600).
33. Login tokens and sessions are random 32-byte values, and only their SHA-256 hashes are stored.
34. A background thread checks the clock every 0.5 seconds, re-reading DATA_DIR/now.txt each time, and sends every due reminder, including those missed while the server was down if the trip has not started.
35. All email goes through one sending function that writes a JSON file with to, subject, body and kind into DATA_DIR/outbox/, so SMS or other channels can be added later in that one place.
36. The email wording lives in a templates.json file, so it can be edited without changing code.
37. The settings are environment variables with these defaults: LOGIN_LINK_MINUTES=30, SESSION_DAYS=30, REMINDER_HOURS=24, LOGIN_PER_EMAIL_PER_HOUR=5.
38. Members and trips are stored as flexible records behind one small storage class, so extra fields or a move to SQLite need no endpoint changes, while the rules stay first-come-first-served, organiser stays yes/no, and the service serves one club of about 200 members with no API versioning.
39. Old trips and outbox files are kept forever, expired login tokens are purged, and every organiser action is appended to DATA_DIR/audit.log with who, what and when, which no endpoint reads.
40. The tests start a real server, move the clock by rewriting now.txt, and check login, sign-up, waiting lists, promotions, cancellation, reminders and restarts.

## Round 2: the walkthrough

41. When a place is offered inside the last 24 hours, the offer stays open for claim_hours (24 hours) or until the trip starts, whichever comes first, and every waiting member is emailed "A place has opened on Ridge Walk: accept it now".
42. When a waiting member sends POST /trips/{id}/accept while a place is offered, that member gets the place and the reply is 200 {"status": "going"}.
43. When a waiting member accepts after someone else has already taken the place, the reply is 409 with the message "Sorry, someone else has already taken that place. You are still on the waiting list."
44. When a waiting member ignores an offer, the member keeps their spot on the waiting list, and offered places do not count toward places_taken.
45. When an offer runs out unaccepted before the trip starts, the place stays open for any waiting member to accept, and nobody is emailed a second time.
46. When a member signs up with a guest_name, the guest takes one extra place, each member may bring at most guest_limit (1) guest per trip, and the member and guest wait and move up together as one booking that needs two free places.
47. When a member drops out, the guest on that booking drops out too, and the going list shows the guest to other members as "Guest of Mary O." and to organisers as the guest's full name next to the member's name, kept after the trip.
48. When a place is still empty 6 hours before a trip starts (empty_place_alert_hours), every organiser gets one email titled "Ridge Walk still has an empty place" giving the trip's title, start time and number of places free.
49. When an organiser lowers a trip's places and someone going then drops out, the freed place goes to the waiting list only once the number going is below the new number of places.

## Round 2: how it is built

50. Every mail gets a reply_to list holding the single address club_contact from config.json, so no organiser's personal address is shown to members.
51. When the MAIL_SENDER module fails to import or its send() raises, the server logs the error to stderr, writes the mail to DATA_DIR/outbox/ instead, and never blocks the sign-up or drop-out that caused it.
52. When DATA_DIR/config.json is missing, the server creates it on first start with club_name "Walking Club" and timezone "Europe/London", and when it holds an invalid value the server refuses to start with a clear message naming that value.
53. GET /trips leaves out past trips unless the call is GET /trips?include_past=true, and cancelled trips that have not yet started stay in the default list for members and organisers alike.
54. GET /log is open to every organiser, returns entries newest first with optional member, trip, from and to filters and a limit of 100 per page, is append-only, and records member sign-ups and drop-outs as well as organiser actions, each with who did it.
55. When state.json cannot be read at startup, the server refuses to start with a clear error, keeps the previous copy as state.json.bak on every write, stores a version number in the file, and finishes its current write and exits cleanly on SIGTERM.

## Round 3: the walkthrough

56. When the first organiser hands over, any organiser can make another member an organiser or take that status away by calling POST /members/{id}/organiser with {"organiser": true} or {"organiser": false}, the change is written to the log, and the reply to demoting the last remaining organiser is 409 with the message "The club must always have at least one organiser."
57. When a member changes their own name, phone or email, or an organiser changes them for a member, the call is PATCH /members/{id}, members can change only their own details, and a new email already belonging to another member gets 409 with the message "That email address already belongs to another member."
58. When a member does not want reminders, they can switch them off with PATCH /members/{id} and {"reminders": false}, while login links and emails about a change to their own place are always sent.
59. When the club needs its data handed to a new person, an organiser calls GET /export to receive all members, trips, sign-ups and the log as one JSON document, and a member calls GET /members/{id}/export to receive their own details and trip history.
60. When a removed member asks to have their data deleted, an organiser calls POST /members/{id}/erase, which replaces that member's name, phone and email with "Former member" on every list, and this is the only way personal details are ever deleted.

## Round 3: how it is built

61. The service stays one club of about 200 members on one install, with no club identifier in any call.
62. The screens may be served from another web address, so the server answers cross-origin requests only from the single address written as "allowed_origin" in DATA_DIR/config.json, which only whoever runs the server can edit, and sends no cross-origin permission when it is empty.
63. Once a day the server copies state.json to DATA_DIR/backups/state-2027-05-01.json (with that day's date), keeps the latest 30 copies, and when a write to state.json fails or 5 mails in a row fail, it writes an alert mail of kind "alert" to the outbox addressed to club_contact, and GET /health then answers 503 with a plain message until a write succeeds.

## Round 4: the walkthrough

64. When a member asks for a login link, the email has kind "login", the subject "Your Walking Club login link", and the body "Hello Mary, here is your link to log in to the Walking Club: https://club.example/login?token=abc123 This link works for 7 days."
65. When anyone types an email address in capital letters, such as "Mary@Example.com", the club finds the member saved as "mary@example.com", because addresses are matched without regard to capitals.
66. When a login request has no email or an email not shaped like an address, the reply is 400 {"error": "invalid_email", "message": "Please enter your email address."}.
67. When someone sends POST /login with a token the club never issued, the reply is 401 {"error": "invalid_token", "message": "That login link is not valid. Please ask for a new one."}.
68. When someone sends POST /login with a link more than 7 days old, the reply is 401 {"error": "link_expired", "message": "That login link has expired. Please ask for a new one."}.
69. When a member logs in with a link, a new session starts, and the sessions the member already has on other phones or computers keep working.
70. When a call arrives with no session, an unknown session or an expired session, the reply is 401 {"error": "not_logged_in", "message": "Please log in again."}.
71. When a removed member uses an old link or an old session, the reply is 401 {"error": "account_off", "message": "This account has been switched off. Please contact the club."}.
72. When a member calls something only organisers may do, the reply is 403 {"error": "organisers_only", "message": "Only organisers can do this."}.
73. When a request body cannot be read as JSON, the reply is 400 {"error": "bad_request", "message": "The request could not be read. Please check it and try again."}.
74. When a call names a trip that does not exist, the reply is 404 {"error": "trip_not_found", "message": "We couldn't find that trip."}, and an unknown member gets the same kind of reply saying "We couldn't find that member."
75. When an organiser adds a member with a blank name, a blank phone number or an email not shaped like an address, the reply is 400 {"error": "invalid_member", "message": "A member needs a name, an email address and a phone number."}.
76. When an organiser adds a member, that member gets an email of kind "welcome" with the subject "Welcome to the Walking Club" and the body "Hello Mary, an organiser has added you to the Walking Club. To log in, ask for a login link with this email address."
77. When an organiser adds the email address of a removed member, that same member is switched back on with their old trip history, their name and phone are replaced by the newly sent ones, and the welcome email is sent.
78. When an organiser tries to remove themselves, the reply is 409 {"error": "cannot_remove_self", "message": "You can't remove yourself from the club. Ask another organiser to do it."}.
79. When an organiser removes a member who is already removed, the reply is 200 and nothing changes.
80. When a member tries to change or export another member's details, the reply is 403 {"error": "not_allowed", "message": "You can only see and change your own details."}.
81. When a member's email address is changed, the old address gets an email of kind "email_changed" with the subject "Your Walking Club email address was changed" and the body "Your email address on the Walking Club is now mary.new@example.com. If this was not you, please contact the club."
82. When an organiser creates a trip, the trip's contacts are that organiser alone, unless the call sends a "contacts" list of organiser member ids.
83. When a trip's contacts include someone who is not an organiser, the reply is 400 {"error": "invalid_trip", "message": "Trip contacts must be organisers of the club."}.
84. When a trip title is longer than 100 characters, the reply is 400 {"error": "invalid_trip", "message": "A trip title can be at most 100 characters."}, and spaces around a title are trimmed before it is saved.
85. When the places on a trip are not a whole number, such as "ten" or 2.5, the reply is 400 {"error": "invalid_trip", "message": "A trip needs a whole number of places, 1 or more."}.
86. When the start time of a trip is not a time like 2027-05-01T08:00:00Z, the reply is 400 {"error": "invalid_trip", "message": "The start time must look like 2027-05-01T08:00:00Z."}.
87. When an organiser edits a trip that has started, the reply is 409 {"error": "trip_closed", "message": "This trip has already started, so it can't be changed."}, and for a cancelled trip the message is "This trip has been cancelled, so it can't be changed."
88. When an organiser cancels a trip that is already cancelled, the reply is 200 and nobody is emailed a second time.
89. When an organiser cancels a trip that has started, the reply is 409 {"error": "trip_closed", "message": "This trip has already started, so it can't be cancelled."}.
90. When anyone logged in looks at a trip, the trip shows "contacts" as a list of each contact's member_id and name, so members know who will answer their replies.
91. When a trip is shown, places_taken counts every person with a place including guests, and does not count people waiting or places being held for an offer.
92. When a member who has a place sees the going list, a name is shown as the first word and the first letter of the last word, so "Mary O'Brien" is "Mary O." and a one-word name like "Mary" is shown whole.
93. When a member is offered a place, that member's "me" shows status "offered" with their position and an "offer_expires_at" time, and a member who brought a guest also sees the guest_name there.
94. When a member signs up with a guest_name that is blank or only spaces, the guest is ignored and the member signs up alone.
95. When a member signs up with a guest for a trip that has only 1 place in total, the reply is 400 {"error": "too_many_people", "message": "This trip has only 1 place, so you can't bring a guest."}.
96. When a place is free and bookings are waiting, the place goes to the waiting list first, so a new sign-up waits at the back and never jumps ahead of people already waiting.
97. When one place is free and the first waiting booking is a member with a guest needing two, the place goes to the next waiting booking that needs one, and the two-person booking keeps its spot at the front.
98. When a member signs up with a guest and the trip is full, the email says "You and your guest are number 1 on the waiting list for Ridge Walk".
99. When a member with a guest is given a place, the email has the usual subject and the body says "You and your guest are both going on Ridge Walk on Saturday 1 May 2027 at 08:00."
100. When an organiser signs a member up on their behalf, the member gets an email with the subject "An organiser has signed you up for Ridge Walk", and the organiser gets the same {"status": ...} reply a member would.
101. When an organiser drops a member out on their behalf, the member gets an email with the subject "An organiser has removed you from Ridge Walk".
102. When an organiser signs up or drops out a member who is unknown or removed, the reply is 404 {"error": "member_not_found", "message": "That member is no longer in the club."}.
103. When an ordinary member sends a member_id or guest_name for someone else, the reply is 403 {"error": "organisers_only", "message": "Only organisers can sign other members up or drop them out."}.
104. When a going member drops out, the confirmation email has the subject "You've dropped out of Ridge Walk".
105. When a waiting member drops out, that member gets an email with the subject "You've left the waiting list for Ridge Walk", and the people behind move up without any email.
106. When a member drops out of a cancelled trip, the reply is 409 {"error": "trip_closed", "message": "This trip has been cancelled, so there is nothing to drop out of."}.
107. When a place is freed or added inside the last 24 hours and no waiting booking is small enough to fit it, nobody is emailed and the place stays free until someone signs up or a fitting booking accepts.
108. When a place is freed inside the last 24 hours, only the waiting bookings that fit the free places are emailed and may accept, so a member with a guest is not told about a single free place.
109. When a trip's places are raised inside the last 24 hours, the new places are offered to everyone waiting to accept first-come, instead of being filled in waiting order.
110. When a place is held for one booking before the last 24 hours, that member gets an email with the subject "A place is being held for you on Ridge Walk" and the body "Accept within 24 hours or the place passes to the next person on the waiting list."
111. When a member accepts a place but no place is on offer, the reply is 409 {"error": "no_offer", "message": "There is no place on offer on this trip right now."}.
112. When a member who is not on the waiting list sends accept, the reply is 409 {"error": "not_waiting", "message": "You are not on the waiting list for this trip."}.
113. When a waiting member accepts while the place is held for someone else, the reply is 409 {"error": "held_for_someone_else", "message": "A place is being held for someone else right now. You are still on the waiting list."}.
114. When a hold runs out unclaimed, the member who let it run out gets an email with the subject "Your hold on a place on Ridge Walk has ended" and keeps their spot on the waiting list.
115. When every waiting booking that fits has let the hold pass, the place becomes open to all of them, and the first to accept gets it.
116. When a hold is still open at the start of the last 24 hours, the hold ends there, and everyone waiting who fits is emailed that the place can now be accepted.
117. When a reminder is sent, the subject is "Reminder: Ridge Walk on Saturday 1 May at 08:00" and the body says "Hello Mary, you are going on Ridge Walk on Saturday 1 May 2027 at 08:00. If you can't come, please drop out as soon as you can so someone on the waiting list can take your place: log in at https://club.example and choose Drop out."
118. When a member who brought a guest gets a reminder, the body says "You and your guest are going" instead of "you are going".
119. When an email mentions a time, the time is written in the club's timezone, such as "Saturday 1 May 2027 at 08:00", while times in the API stay in UTC.
120. When an organiser changes a trip's start time, the email to everyone going or waiting has the subject "Ridge Walk has moved to Sunday 2 May at 09:00".
121. When a trip is cancelled, the body of the email says "Ridge Walk on Saturday 1 May 2027 at 08:00 has been cancelled. If you have questions, reply to this email."
122. When a trip still has free places 6 hours before it starts, the trip's contacts get one email, and the body says "Ridge Walk on Saturday 1 May 2027 at 08:00 still has 2 places free."
123. When a trip is created or its start moved to less than 6 hours ahead with places free, the empty-place email is sent at once, and it is never sent twice for the same trip or for a cancelled trip.

## Round 5: how it is built

124. The server reads the environment variables PORT and DATA_DIR, which are required, and ORGANISER_EMAIL, which is required only on the first start and ignored afterwards.
125. The environment variable MAIL_SENDER is optional and holds the name of a Python module with a send(message) function; when it is unset, mail is written to DATA_DIR/outbox/.
126. The environment variable IMPORT_FILE is optional and holds the path of a file made by GET /export; the server loads it only when DATA_DIR/state.json does not yet exist, and otherwise refuses to start with a message saying the club already has data.
127. DATA_DIR/config.json holds the club's settings with these defaults: club_name "Walking Club", timezone "Europe/London", site_url "https://club.example", login_link_days 7, session_days 90, login_requests_per_email_per_hour 3, reminder_days 2, reminder_hour 9, late_window_hours 24, guest_limit 1, empty_place_alert_hours 6, claim_hours 24, club_contact "" and allowed_origin "".
128. The server fills in any key missing from config.json with its default and writes the completed file back, so the club can see every setting it can change.
129. A setting in config.json that is not of the expected type (a whole number of 1 or more for the numbers, reminder_hour from 0 to 23, a text value for the rest, a known timezone name for timezone) stops the server from starting, and the message names that setting and its value.
130. All data is kept in DATA_DIR/state.json as one JSON document with the keys version (1), members, trips, sessions, login_tokens, reminders_sent, mail_failures, log and next_ids, written to a temporary file and renamed into place.
131. A member is stored as id, email (lower case), name, phone, organiser, active, reminders and erased, and an id is a whole number counting up from 1 separately for members, trips and log entries.
132. A trip is stored with its contacts, its cancelled flag, its bookings in sign-up order (each with member_id, guest_name, status and the time it was made), and its current offer (booking, offer_expires_at, or open to all).
133. Every refused call has a JSON body of the form {"error": "<code>", "message": "<one plain sentence>"}, and this also applies to the refusals already described above that gave only a code, using the messages the client wrote for them.
134. A call to an address the server does not serve gets 404 {"error": "not_found", "message": "There is nothing at that address."}.
135. A call with a method that address does not allow gets 405 {"error": "method_not_allowed", "message": "That action is not available here."}.
136. When a waiting member sends accept after the place has gone, or someone not on the list sends it, the reply is 409 {"error": "place_gone", "message": "Sorry, that place has gone."}, and a repeat accept from the member who took the place is 200 {"status": "going"}.
137. GET /members is an organiser-only call that returns 200 {"members": [{"id", "email", "name", "phone", "organiser", "active", "reminders"}]} in order of id.
138. GET /members/{id} may be called by an organiser for anyone and by a member for themselves only, and returns that same member record, with a 403 not_allowed reply to anyone else.
139. PATCH /members/{id} accepts any of name, phone, email and reminders, replies 200 with the updated member record, and refuses a blank name or phone or a badly shaped email with 400 {"error": "invalid_member"}.
140. POST /members/{id}/organiser replies 200 {"organiser": true or false}, and DELETE /members/{id} switches the member off by setting active to false and replies 200 {}.
141. POST /trips and PATCH /trips/{id} also accept "contacts", a list of organiser member ids, and POST /trips replies 201 {"id": ...}.
142. POST /trips/{id}/signup and POST /trips/{id}/dropout accept optional member_id and guest_name, and the signup reply is {"status": "going"} or {"status": "waiting", "position": 1}, with "guest_name" added when a guest is booked.
143. POST /trips/{id}/accept takes {} and replies 200 {"status": "going"} to the member who now has the place.
144. Each trip in a reply also has "cancelled" (true or false), "contacts" as a list of {"member_id", "name"}, and "me" as {"status": "going" or "waiting" or "offered" or "none", "position", "guest_name", "offer_expires_at"}, where position, guest_name and offer_expires_at are null when they do not apply.
145. For a member who has a place, GET /trips/{id} also has "going" as a list of {"name"} entries such as "Mary O." and "Guest of Mary O.", and for a member without a place it has "going_count" instead.
146. For organisers, each entry in "going" and "waiting" is {"member_id", "name", "phone", "guest_name"} with guest_name null when there is no guest, and organisers also see "going_count".
147. GET /log replies 200 {"entries": [{"id", "who": {"member_id", "name"}, "what", "when", "member_id", "trip_id"}], "next_before": <entry id or null>}, where "what" is a plain phrase such as "signed up" or "cancelled the trip", and the call takes the query values member, trip, from, to, limit and before.
148. The log is stored in the "log" list of state.json and each entry is also appended as one JSON line to DATA_DIR/audit.log.
149. GET /mail/failures is organiser-only and replies 200 {"failures": [{"id", "to", "subject", "body", "kind", "reply_to", "error", "failed_at"}]}, newest first.
150. The message passed to send() and written to an outbox file is {"to", "subject", "body", "kind", "reply_to"}, and an outbox file is named like 0001-login.json, numbered in the order the mail was made.
151. The mail kinds I add besides login, reminder, welcome, email_changed and alert are signed_up, waiting, promoted, dropped_out, left_waiting, offer, hold, hold_ended, moved, cancelled, empty_place, organiser_signup and organiser_dropout.
152. The wording of each kind lives in templates/<kind>.txt beside server.py, where the first line is "Subject: ...", then a blank line, then the body, and the places to fill in are written {name}, {title}, {when}, {link}, {places_free}, {new_email}, {club_name} and {site_url}.
153. Login tokens and sessions are looked up by the SHA-256 of the value, a token keeps its issue time so the server can answer link_expired separately from invalid_token, and expired tokens are removed once a day.
154. GET /health answers 200 {"status": "ok"} normally and 503 {"status": "unavailable", "message": "The club's data could not be saved. An organiser has been alerted."} while saving is failing.
155. GET /export is organiser-only and returns the whole contents of state.json plus the current config.json under "config", so that it includes the waiting order, offers, sent reminders, failed mail and the log.
156. Starting a new server with IMPORT_FILE set to that export writes its state.json and config.json from it and then behaves exactly as the old server did, including reminders already sent, which are not sent again.
157. GET /members/{id}/export replies 200 {"member": {the member record}, "trips": [{"trip_id", "title", "starts_at", "status", "guest_name"}]}.
158. One lock guards the state, so the web handlers and the 0.5-second timer thread never change it at the same time.
159. The tests are Python unittest files in tests/, run with python3 -m unittest discover tests, and each test starts a real server on a free port with a fresh DATA_DIR.
160. The tests cover login links and sessions, refusal bodies, sign-up, waiting lists and guests, promotion, the last-24-hours offers and accepts, holds, cancellation, reminders on a moved clock, member removal and re-adding, the log, failed mail, export and import, and restarts.

## Round 6: questions

161. When a member is removed from the club while they are going on a future trip with a guest, should the guest's place be freed too and passed on to the waiting list like any other place?
162. If an organiser lowers a trip's places and a member who is going wants to bring a guest after the fact, or a trip's guest_limit is changed in config.json while bookings exist, should existing guest bookings stay as they are?
163. When an organiser is removed from the club, should they also be taken out of the contacts of every trip they were a contact for, so that reply_to falls back to club_contact if no contacts remain?
164. Should an organiser be able to see the full list of trips including past ones through GET /trips?include_past=true, and should members also be able to see past trips, or only their own past trips?
165. When the first organiser starts the server for the first time, should that organiser's name and phone be anything in particular, or is a placeholder (for example the email address as name and an empty phone) acceptable until they edit it?
166. When a trip's start time is moved later than the 2-day reminder time after a reminder has already been sent, should members get a second reminder at the new reminder time, or does 'nobody receives more than one reminder per trip' always win?
167. Should the reminder_hour of 09:00 be applied in the club's timezone even if that hour falls on a daylight-saving change day, and is it acceptable that a trip starting before 09:00 two days ahead still gets its reminder at 09:00 two days before?
168. Is there a maximum number of places per trip or a maximum waiting list length you want enforced?
169. Should the welcome email, login emails and other mail to a member whose reminders are switched off still be sent exactly as described, and should organisers be able to switch reminders back on for a member who asked by phone?
170. Do you want trip descriptions, meeting points or any other fields on a trip beyond title, start time and places, such as a meeting place that goes in the reminder email?
