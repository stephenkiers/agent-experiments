# The proposal, as the client read it

## Round 1: the walkthrough

1. When a member asks for a login link, they get an email with a link that works once and expires 30 minutes later.
2. When someone who is not a member asks for a login link, they get the same 200 reply as a member and no email is sent.
3. When anyone asks for a 6th login link for the same email address within an hour, the request is refused with 429 and the message "Too many login requests, try again later".
4. After logging in, a member stays logged in for 30 days and then must ask for a new link.
5. GET /trips lists only upcoming trips that are not cancelled, and each trip shows the member their own status, such as "going" or "waiting, position 2".
6. When a member opens a cancelled trip by its id, they still see it marked "cancelled": true and signing up for it is refused with 409.
7. When a member signs up and there is room, they are going and get an email "You are going on Ridge Walk", and when the trip is full they are put on the waiting list and the reply shows their position, for example 2.
8. When a member signs up for a trip they are already on, or drops out of a trip they are not on, the reply is 200 with their current status and nothing changes.
9. When a member who is going drops out, the first person waiting gets the place automatically, in strict order, with no need to confirm, and is emailed "You now have a place on Ridge Walk".
10. When a member who dropped out signs up again, they go to the back of the waiting list, or straight to going if a place is free.
11. When a member tries to sign up or drop out after the trip has started or been cancelled, the request is refused with 409 and the message "This trip has already started" or "This trip is cancelled".
12. Members see only how many places are taken, and only organisers see the names and phone numbers of who is going and waiting.
13. Every email about a trip contains only the trip title and time and never another member's details, and organisers are not emailed when members sign up or drop out.
14. Going members get a reminder email 24 hours before the trip starts, and waiting members get none.
15. When a member signs up less than 24 hours before the start, they get only the confirmation email and no reminder.
16. When an organiser creates a trip, the title must be 1 to 100 characters, places must be a whole number from 1 to 500, and starts_at must be in the future, otherwise the request is refused with 400.
17. When an organiser raises the places on a trip from 10 to 12, the first 2 waiting people are promoted automatically in order and emailed.
18. When an organiser lowers the places below the number already going, the change is refused with 409 and the message "12 people are already going", and this rule sits in one place so it can change later.
19. When an organiser changes a trip's title or start time, everyone going or waiting is emailed the new details and the reminder moves to 24 hours before the new start.
20. When an organiser cancels a trip, everyone going or waiting is emailed "Ridge Walk is cancelled" and the reminder for that trip is never sent.
21. When an organiser adds a member whose email is already used, ignoring upper or lower case, the request is refused with 409.
22. An organiser can make other organisers by sending organiser: true and can delete them, but deleting the last remaining organiser is refused with 409.
23. Organisers can sign up for trips like any member, and every member can sign up or drop out only themselves, never someone else.
24. When an organiser deletes a member, that member is removed from all upcoming trips, the people waiting are promoted and emailed, their sessions and login links stop working immediately, and their personal details and signups are erased with no attendance history kept.
25. Members cannot edit their own details in this version, and a member who wants their data deleted asks an organiser.
26. There is no limit on how many trips a member can join, and a member can be on trips that overlap in time.
27. The screens' builder checks for changes by calling the API again, and there are no webhooks and no /v1 prefix on the paths.

## Round 1: how it is built

28. All trips, members, signups, waiting lists, sessions and reminder records are saved to one JSON file under DATA_DIR, written atomically after every change, and each reminder is marked sent in the same write so a restart neither repeats nor misses it.
29. Login and session tokens are stored only as SHA-256 hashes, and every file under DATA_DIR is written with owner-only permissions (0600).
30. The server runs as one process on one machine, and several instances sharing one DATA_DIR are not supported.
31. All saving goes through one small storage module and all email through one send function that writes the outbox file, so a real database or mail service can replace them later.
32. When an outbox file cannot be written, the server logs the error and retries every 60 seconds until the email is written.
33. Email wording lives in one templates file in the code, and organisers cannot edit it themselves.
34. Future trip rules, roles such as trip leader, and extra member or trip fields are stored as optional fields, and nothing for them is built now.
35. Signups, promotions, emails sent and errors are logged to DATA_DIR/server.log, and outbox files are kept forever.
36. The settings are login_link_minutes 30, session_days 30, reminder_hours 24 and login_requests_per_hour 5, kept in DATA_DIR/settings.json with these defaults.
37. Tests move the clock through now.txt and check each decision above, including promotion order, reminders sent once, restart survival and the refusals.

## Round 2: the walkthrough

38. When a member signs up with a guest and only one place is left, the member and the guest go on the waiting list together as one entry, and the reply says {"status": "waiting", "position": 3}.
39. When a member who has a guest drops out, the guest drops out too and both places are freed, and a guest can only be added at sign-up, so to change it the member drops out and signs up again; the guest's name is shown to organisers only and no email or phone is kept for guests.
40. When a place frees up in the last 24 hours before a trip, everyone waiting is emailed "A place has come up on Ridge Walk", and each offer stays open until the trip starts or the place is taken.
41. When a waiting member accepts an offer and gets the place, the other waiting members stay on the list in their old order, and anyone who accepts too late is refused with 409 and "Sorry, that place has already been taken."
42. When an organiser raises the places on a trip, the freed places go automatically to the waiting people in order with an email, even inside the last 24 hours, because the organiser chose to add them; and when an organiser lowers the places below the number going, nobody is promoted until the number going falls below the new places number, and the waiting members are told nothing in the meantime.
43. Going members get one reminder at 9:00 club time two days before the trip, waiting members get none, a member who is going and signs up after that time gets one reminder straight away even if the trip starts in a few minutes, a moved trip gets a fresh reminder at its new time only if none was sent before, and changing the places never resends one.
44. When someone who is not a member asks for a login link, the reply is the same 200 as for a member and no email is sent so nobody can find out who belongs, and the sixth request for one address within an hour is refused with 429 and "Too many login requests, so please try again in an hour."
45. A member who is going sees other going members as first name and initial, for example "Mary O." (a single word for a single-word name), waiting members are never listed to other members, a removed member still appears by name in past trips' going lists, the waiting member who gets their place is simply emailed, the removed member gets no email, and organisers are never emailed when members sign up or drop out.

## Round 2: how it is built

46. Each email's reply_to is the organiser who created the trip plus any other organisers an organiser adds to it, falling back to club_contact_email in config.json (default: the ORGANISER_EMAIL address) when none are left, and organisers' own addresses being visible to trip members this way is accepted.
47. With AUTH=header the server trusts X-Member-Email only from 127.0.0.1 unless TRUSTED_PROXY names another address, the email must still match an active member an organiser added, and /login/request and /login are then switched off and answer 404.
48. GET /log, GET /mail/failures and GET /export are organiser-only with no extra login, GET /log accepts ?trip_id=, ?member_id= and ?since= filters, an organiser may act for any member including other organisers with every action logged with the organiser's id and time, and the log, past trips and switched-off members are kept forever, planning for about 50 trips a year.
49. GET /export contains members, trips, signups, the log and config but no sessions, login tokens or outbox mail so everyone logs in again after an import, and starting with IMPORT_FILE on a DATA_DIR that already holds data refuses to start with "DATA_DIR is not empty, so nothing was imported."
50. When config.json is missing the server starts with defaults and logs a warning, and when a value is bad (for example an unknown timezone) it refuses to start and names the value, with the defaults being timezone Europe/London, club_name "Our Walking Club", reminder_days 2, reminder_hour 9, late_window_hours 24, guest_limit 1, login_link_days 7, session_days 90 and login_requests_per_hour 5, all re-read on every use so no restart is needed.
51. MAIL_SENDER is a dotted module name such as mypkg.mailer read only from the environment, each send() gets 10 seconds, a failure or timeout is listed at /mail/failures with any login token shown as "[hidden]" and is not retried automatically, and each mail kind has a plain-text file such as templates/reminder.txt with placeholders {title}, {starts_at} and {club_name} where times are written in club time.
52. GET /trips returns upcoming trips including cancelled ones marked "cancelled": true, soonest first, and adds past trips, cancelled or not, only when the call has ?include_past=true.

## Round 3: the walkthrough

53. When the national association's single login is switched on with AUTH=header, the club's own member list stays the only source of truth, and only an organiser can add or switch off a member here.
54. When the club grows or another club wants the service, each club runs its own copy of the server with its own DATA_DIR, so members, organisers and settings are never shared between clubs.
55. When a committee changes a rule such as the late window of 24 hours or the guest limit of 1 in config.json, the new value applies to every trip from the next start of the server, including trips that are already open for sign-up.
56. When a member wants their data exported or erased, they ask an organiser, who switches the member off so the name stays on past trips' going lists and the log of past trips is unchanged.
57. When the club moves to a mail service or wants other kinds of message, every member is still contacted by plain-text English email only, and members cannot choose another way to be contacted in this version.

## Round 3: how it is built

58. Nothing is pushed to other systems, so the screens and any later app or calendar feed poll the API, and no webhooks or sync with the national association are built.
59. Members, trips, sign-ups, switched-off members and the log are kept forever, and a member's erasure request is handled by an organiser switching them off, with no automatic deletion.
60. A volunteer who is not technical can back up the club by saving the file from GET /export, and a lost organiser account is recovered by restarting the server with ORGANISER_EMAIL set to a new address, which is added as an organiser if it is not one already.

## Round 4: the walkthrough

61. When a member asks for a login link, the email has the subject "Your login link for Our Walking Club" and a body that reads "Hello Mary, use this link to log in: https://club.example/login?token=abc123. The link works for 7 days. If you did not ask for it, you can ignore this email."
62. When a member asks for a login link, the address is matched ignoring upper and lower case, so "MARY@Example.com" reaches the member added as "mary@example.com".
63. When someone asks for a login link without giving an email address, the request is refused with 400 and the message "Please give an email address."
64. When someone logs in with a login link that is wrong or older than 7 days, the request is refused with 401 and the message "That login link is not valid or has expired."
65. When a call arrives with no session, a wrong session, or a session of a member who has been switched off, the call is refused with 401 and the message "Please log in again."
66. When a member tries to do something only organisers may do, such as creating a trip, the call is refused with 403 and the message "Only organisers can do that."
67. When a call names a trip or a member that does not exist, the call is refused with 404 and the message "There is no such trip." or "There is no such member."
68. When a call has a body that cannot be read as JSON, the call is refused with 400 and the message "The request could not be read."
69. When an organiser adds a member, the name must be 1 to 100 characters, the email must contain an @, and the phone is optional and may be left as an empty string, otherwise the request is refused with 400 and a message such as "Please give a name of 1 to 100 characters."
70. When an organiser adds a member, that member is emailed "Welcome to Our Walking Club" with the text "You have been added to Our Walking Club. To log in, ask for a login link with this email address."
71. When an organiser adds a member whose email belongs to a member who was switched off, that member is switched back on with the new details and the same id, and past trips still show them.
72. When an organiser switches off a member who is already switched off, the reply is 200 and nothing changes.
73. When an organiser switches off themselves while other organisers remain, the request is accepted and their session stops working at once.
74. Times in replies are written in club time with the offset, for example "2027-07-03T09:00:00+01:00", and times sent in are accepted with any offset.
75. When a member opens GET /trips, each trip shows id, title, starts_at, places, places_taken, cancelled and a "me" block such as {"status": "waiting", "position": 2}, and a member with no part in the trip sees {"status": "none"}.
76. When a trip has a guest booked, places_taken counts the member and the guest as 2.
77. When two trips start at the same moment, the one created first is listed first.
78. When a member signs up and gives a guest_name, the name must be 1 to 100 characters, otherwise the request is refused with 400 and the message "Please give the guest's name."
79. When a member signs up with a guest and the guest limit is already used, the request is refused with 409 and the message "Only 1 guest can come with each member."
80. When a member is already going and signs up again with a guest_name and a place is free, the guest is added and the member keeps their place, so nobody has to drop out and start again.
81. When a member is already going and signs up again with a guest_name and no place is free, the request is refused with 409 and the message "There is no room for a guest on Ridge Walk."
82. When a member who is going signs up again with no guest_name, the guest stays as booked and nothing changes.
83. When a member joins the waiting list, the email reads "You are on the waiting list for Ridge Walk, at position 2. We will email you if a place comes up."
84. When a member drops out, the email reads "You have dropped out of Ridge Walk on Saturday 3 July 2027 at 09:00."
85. When a member who is waiting drops out, the people behind move up one position and are not emailed.
86. When the signup is for a trip id that is not a whole number or the body names a member_id by a member, the call is refused with 403 and the message "Only organisers can sign up someone else."
87. When an organiser signs up or drops out a member, the member is emailed "An organiser has signed you up for Ridge Walk." or "An organiser has taken you off Ridge Walk."
88. When an organiser names a member_id that does not exist or has been switched off, the call is refused with 404 and the message "There is no such member."
89. When a place frees up in the last 24 hours and nobody has taken it, a member who signs up in that time takes the place straight away, because the first to ask gets it.
90. When a waiting member sends accept and no place is on offer, the request is refused with 409 and the message "There is no place on offer for Ridge Walk right now."
91. When a waiting member with a guest sends accept and only one place is free, the request is refused with 409 and the message "Two places are needed and only one is free."
92. When a waiting member sends accept and gets the place, the reply is 200 {"status": "going"} and the email reads "You now have a place on Ridge Walk."
93. When a place that was offered is taken and no place is left, each other waiting member who was emailed the offer gets "The place on Ridge Walk has been taken. You are still on the waiting list at position 1."
94. When an organiser raises the places by 2 inside the last 24 hours with 3 people waiting, all 3 are emailed the offer and the first 2 to accept get the places.
95. When an organiser lowers the places below the number going, the reply is 200, nobody is emailed, and the trip shows places_taken larger than places.
96. When an organiser changes places to 0, a negative number or a number above 500, the request is refused with 400 and the message "Places must be a whole number from 1 to 500."
97. When an organiser changes starts_at to a time that has passed, the request is refused with 400 and the message "The start time must be in the future."
98. When an organiser changes a trip that is cancelled, the request is refused with 409 and the message "This trip is cancelled."
99. When an organiser cancels a trip that is already cancelled, the reply is 200 and nobody is emailed again.
100. When an organiser changes a trip's title or start time, the email reads "Ridge Walk has changed. It is now called Ridge Walk and starts on Saturday 10 July 2027 at 09:00."
101. When an organiser adds another organiser to a trip's contacts, the organiser is named in the trip's "contacts" list in PATCH /trips/{id} by email address.
102. When a trip is created, the creator is its first contact, and the trip's organiser view shows the contacts list.
103. When a reminder is sent, the subject is "Reminder: Ridge Walk on Saturday 3 July at 09:00" and the body reads "This is a reminder that Ridge Walk starts on Saturday 3 July 2027 at 09:00. If you can no longer come, please drop out so someone else can have your place."
104. When an organiser cancels a trip, no reminder is sent for it, and a trip that is moved to a new time instead keeps its reminder rule as set out above.
105. When a place is still empty 6 hours before the start, the trip's contacts get one email "Ridge Walk still has an empty place" and no second one is sent for that trip.
106. When an email cannot be written, the sign-up or change still goes through, and GET /mail/failures lists each failure with to, subject, kind, the error text and the time.
107. When an organiser opens GET /trips/{id}, the going list shows each member's name, phone and guest_name, and the waiting list shows the same in order.
108. When an organiser opens GET /log with no filter, the entries are listed newest first, and an unreadable ?since= value is refused with 400 and the message "The since time could not be read."
109. When a member signs up, drops out or accepts for themselves, the log records it with by set to the member's own email, so a member's own actions can be checked too.
110. The log actions are written as plain words: signup, dropout, accept, trip_created, trip_changed, trip_cancelled, member_added and member_switched_off.
111. GET /export is one JSON file with the keys members, trips, signups, log, mail_failures and config, and members keep their ids when it is imported.
112. When the server starts with IMPORT_FILE and the file cannot be read as an export, the server refuses to start and the message names the file.

## Round 5: how it is built

113. All data is kept in one JSON file at DATA_DIR/state.json, written to a temporary file, flushed to disk and renamed over the old one after every change, with permissions 0600.
114. Every request is handled while holding one lock, so two people asking for the last place at once are served one after the other and exactly one gets it.
115. Waiting entries carry an ever-increasing sequence number, and a position is worked out as the entry's rank among the waiting entries of that trip, counting from 1.
116. Ids for members and trips are whole numbers handed out in order starting at 1, and they are kept when an export is imported.
117. A background thread wakes every 500 milliseconds, reads now.txt afresh, and sends any reminder, empty-place alert or other timed mail that has come due.
118. The settings live in DATA_DIR/config.json, which is read once at start, and the keys I add to those the client named are login_link_days (default 7), session_days (default 90), login_requests_per_hour (default 3) and club_contact_email (default: the ORGANISER_EMAIL address).
119. When config.json is absent the server logs a warning and uses the defaults, and when a value is bad the server prints one line such as "config.json: timezone 'Mars/Base' is not a known time zone." and exits.
120. AUTH is an environment variable taking the value "links" (the default) or "header", and any other value stops the server with one line naming AUTH.
121. TRUSTED_PROXY is an environment variable holding one IP address, it is empty by default, and in header mode a request carrying X-Member-Email is accepted only when it comes from 127.0.0.1 or from that address.
122. In header mode a request whose X-Member-Email is missing or does not match an active member is refused with 401 and the message "Please log in again."
123. MAIL_SENDER is an environment variable holding a dotted module name, it is empty by default, and when it is empty the built-in sender writes the outbox files.
124. The module named by MAIL_SENDER must offer send(message), where message is a dictionary with the keys to, subject, body, kind and reply_to, and a call that raises an error or takes over 10 seconds counts as a failure.
125. Each outbox file is named with a zero-padded counter such as 000012.json and holds to, subject, body, kind and reply_to, where reply_to is a list of email addresses.
126. The mail kinds I use are login, reminder, welcome, confirmed, waiting, promoted, offer, taken, dropout, changed, cancelled, empty_place, organiser_signup and organiser_dropout.
127. Each mail kind has a file templates/<kind>.txt beside server.py whose first line is the subject and whose remaining lines are the body, with the placeholders {name}, {title}, {starts_at}, {club_name}, {position} and {link} filled in where that kind needs them.
128. Every time written in a mail looks like "Saturday 3 July 2027 at 09:00" in club time on a 24-hour clock.
129. A login link is stored as a SHA-256 hash with its member and expiry, may be used any number of times until it is 7 days old, and logging in with it gives a new session.
130. The rate limit for login links counts every request for an address, trimmed of spaces and lowercased, whether or not it belongs to a member, and the 4th request within an hour gets the same 200 reply with no email sent.
131. A refused request gets a JSON body of the form {"error": "Please log in again."}, where the value is a full sentence ending in a full stop.
132. A path that does not exist is refused with 404 and {"error": "There is no such page."}.
133. A request to PATCH /trips/{id} with a contacts value that is not a list of existing organisers' member ids is refused with 400 and {"error": "Contacts must be organisers who exist."}.
134. POST /trips/{id}/accept can be called by a member, has an empty body {}, and replies 200 {"status": "going"}.
135. GET /log can be called only by an organiser and replies 200 {"entries": [...]}, each entry being {"at", "by", "action", "member", "trip_id"} with at in club time and by and member as email addresses (null where none applies).
136. GET /mail/failures can be called only by an organiser and replies 200 {"failures": [...]}, each being {"to", "subject", "kind", "error", "at"} with any login token in the subject or body shown as "[hidden]".
137. GET /export can be called only by an organiser and replies 200 with one JSON object whose keys are members, trips, signups, log, mail_failures and config.
138. Every trip returned to anyone has the extra fields cancelled (true or false) and me, and me is {"status": "going"}, {"status": "waiting", "position": 2}, {"status": "offered", "position": 2} or {"status": "none"}.
139. A trip returned to a member who is going also has going_names, a list of strings such as "Mary O.", and a trip returned to any other member has no names at all.
140. A trip returned to an organiser also has contacts, a list of member ids, and each going or waiting entry is {"member_id", "name", "phone", "guest_name"} with guest_name null when there is no guest.
141. GET /trips accepts ?include_past=true, lists trips soonest first with the older-created trip first on a tie, and replies {"trips": [...]}.
142. POST /trips/{id}/signup accepts {"guest_name": "..."} and, for an organiser acting for someone else, {"member_id": 7}, and POST /trips/{id}/dropout accepts the same member_id.
143. A dropout that succeeds replies 200 {"status": "none"}, and a sign-up repeated by a member replies exactly as the first one did.
144. POST /trips, POST /trips/{id}/cancel and PATCH /trips/{id} reply with the trip as an organiser sees it, and POST /members replies 201 {"id": 7}.
145. The organiser named in ORGANISER_EMAIL is added as an organiser on every start if that address is not already an organiser, and with the name "Organiser" when the member is new.
146. Reminders, the empty-place alert and the "taken" mails are each recorded in state.json in the same write that causes them, so a restart or a jump of the clock never sends one twice.
147. All saving goes through storage.py and all mail through mailer.py, and sending a mail never makes the request that caused it fail.
148. Events are logged to DATA_DIR/server.log with a time, a level and one line of text.
149. IMPORT_FILE is an environment variable holding a path to an export, and the server reads it only when DATA_DIR holds no state.json.
150. An import restores members, trips, signups, the log, mail_failures and config, and leaves no sessions or login links, so everyone asks for a new link.
151. The tests are Python unittest files that start server.py on a free port with a fresh temporary DATA_DIR and talk to it only over HTTP, moving the clock by rewriting now.txt.
152. The tests cover login links used twice and expiring after 7 days, the 3-an-hour limit with the same reply for strangers, the last place won by exactly one of two simultaneous sign-ups, and promotion order.
