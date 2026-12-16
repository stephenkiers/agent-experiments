# The proposal, as the client read it

## Round 1: the walkthrough

1. When a member asks for a login link, the club emails them a message titled "Your Walking Club login link" containing a link like https://club.example/login?token=Xk29fQ that works once and expires after 15 minutes.
2. When someone who is not a member asks for a login link, the club gives the same 200 answer as for a member and sends no email, so nobody can find out who belongs.
3. When a member opens a login link that has expired or was already used, the club answers 400 with the message "This login link has expired or was already used. Please request a new one."
4. Once a member has logged in, they stay logged in for 30 days and then ask for a new link.
5. When one email address or one IP address asks for login links more than 5 times in an hour, the club answers 429 with "Too many login requests, please try again in an hour."
6. Every logged-in member sees all trips, past and upcoming, each with title, start time, places, places taken, a cancelled yes/no mark, and their own status ("going", "waiting" with position, or "not signed up"), and GET /me/signups lists only the trips they are on.
7. Regular members see only the number of people going on a trip, while names and phone numbers are visible to organisers only, and the club will not show other members' emails to anyone.
8. When a member signs up for a trip with a free place, they are going at once and get an email titled "You're going on Ben Nevis Day Walk".
9. When a member signs up for a full trip, they join the waiting list and get an email titled "You're on the waiting list for Ben Nevis Day Walk (position 2)".
10. When a member who is already going or waiting signs up again, the club answers 200 with their current status and sends no second email.
11. When a going member drops out, they get an email titled "You've dropped out of Ben Nevis Day Walk", and dropping out close to the start is treated exactly like any other dropout.
12. When a member who is not signed up drops out, the club answers 200 and changes nothing.
13. When a going member drops out of a full trip, the first waiting person is promoted to going straight away with no confirmation step, strictly first come first served with no priority rules or per-member limits, and gets the email "A place has opened up on Ben Nevis Day Walk: you are now going."
14. Organisers receive no emails about signups, dropouts or full trips, because only members get emails.
15. When a member signs up or drops out of a trip that has started or been cancelled, the club answers 409 with "This trip has already started." or "This trip has been cancelled.", and there is no signup deadline before the start.
16. When an organiser creates a trip, they give only a title, a start time and a number of places, such as "Ben Nevis Day Walk", 2027-05-01T08:00:00Z and 12 places.
17. When an organiser raises a trip's places, waiting people are promoted in order until the places are full, and each gets the promotion email.
18. When an organiser lowers a trip's places below the number already going, everyone going keeps their place, new signups join the waiting list, and nobody on the waiting list is promoted until going falls below the new number.
19. When an organiser changes a trip's title or start time, everyone going or waiting gets the email "Trip changed: Ben Nevis Day Walk now starts 2027-05-02 08:00 UTC".
20. Every person who is going gets one reminder email titled "Reminder: Ben Nevis Day Walk starts tomorrow" 24 hours before the start, and people on the waiting list get none.
21. When an organiser moves a trip's start time, the reminder moves to 24 hours before the new time and goes out again even if one was already sent.
22. When a trip is created or moved, or a member signs up, already inside the final 24 hours, no extra reminder is sent, but if the clock jumps past the 24-hour point of a trip that has not started, the reminder goes out once straight away.
23. When a waiting person is promoted inside the final 24 hours, they still get the promotion email.
24. When an organiser cancels a trip, everyone going or waiting gets the email "Trip cancelled: Ben Nevis Day Walk", no reminder is sent, and the trip stays in the list marked cancelled.
25. When an organiser adds a member with an email, name and optional phone, the email must be new (ignoring capital letters), and a duplicate gets 409 with "A member with this email already exists."
26. When an organiser adds a member, the new member gets a welcome email with a login link, and a removed member's email can be added again later.
27. When an organiser sets organiser to true on a new member, or later changes it with PATCH /members/{id}, that member becomes or stops being an organiser, and removing yourself or the last organiser is refused with 409 "The club must keep at least one organiser."
28. When an organiser removes a member, that member's future signups are cancelled and waiting people are promoted and emailed, their sessions end at once, they get the email "Your Walking Club membership has ended", and their name, email and phone are erased so past trips show "Former member".
29. Members can see and change their own name and phone at GET and PATCH /me, but only an organiser can change a member's email, and doing so ends that member's sessions and unused login links.
30. When a member phones in or has no email, an organiser can sign them up or remove them from a trip on their behalf under the same places rules and the member gets the usual email, while members can never act for someone else.
31. Emails contain only the trip title, time and the recipient's own status and never another member's details, and the club rejects badly formed emails, names over 100 characters, phones over 30 characters and request bodies over 10 KB with a 400 and a plain message.

## Round 1: how it is built

32. All data lives as JSON files under DATA_DIR, each written to a temporary file and renamed into place, so trips, signups, waiting lists, sessions, login links and sent-reminder marks survive a crash or restart and no reminder goes out twice.
33. Storage sits behind one small storage class so a database can replace the files later, and backup is simply copying DATA_DIR.
34. Login links and sessions are stored only as SHA-256 hashes, and the data files are readable only by the server's user (mode 600).
35. The first organiser is created from ORGANISER_EMAIL at first start.
36. Mail goes through one sender class that writes outbox files with to, subject, body and kind, so an SMTP or API sender can replace it later.
37. The kinds are "login", "reminder", "welcome", "signup", "waitlist", "promoted", "dropout", "trip_changed", "trip_cancelled" and "removed".
38. Email wording lives in a templates.json file next to server.py so organisers can edit it without touching code.
39. The 15-minute link life, 30-day session life, 24-hour reminder lead and login rate limits are settings with these defaults, overridable by environment variables.
40. A background thread rereads now.txt and checks for due reminders every 0.5 seconds, and every sent email and every error is also appended to DATA_DIR/server.log, while the outbox is never deleted automatically.

## Round 2: the walkthrough

41. When a place opens on a trip less than 24 hours before it starts (the late window, set as late_window_hours in config.json, default 24, counted back from the start and not from the reminder time), nobody is moved up automatically and everyone waiting gets an email titled "A place has opened on Ben Nevis Day Walk: accept it to take it".
42. When an organiser raises a trip's places or removes a member inside the late window, the same first-to-accept rule applies, and the offer stays open until the trip starts.
43. When a waiting member accepts a place that someone else took first, the club answers 409 with "Sorry, that place has already been taken. You are still on the waiting list."
44. When a member signs up with a guest and only one place is free, both go on the waiting list and the member sees "Only 1 place is left and you need 2, so you are waiting at position 3."
45. When one place opens and the first person waiting needs two, that person is skipped for the next person who needs one and keeps their position in the queue.
46. When a going member drops out, their guest drops out with them, and a single guest_name with a limit of one guest is the final shape.
47. A guest's name is shown only to organisers and to the member who brought them, so other people going see the guest only as one extra place taken.
48. When an organiser removes a member, the member's name and past attendance stay in the club's history and only their email and phone are erased.
49. When an organiser is removed or stops being an organiser, they are taken off every trip's contacts, and any current organiser can change a trip's contacts.
50. The reminder email titled "Reminder: Ben Nevis Day Walk starts tomorrow" adds one line: "To drop out, log in at https://club.example and press Drop out on the trip page, or reply to this email."

## Round 2: how it is built

51. The club contact is a club_contact setting in config.json whose default is the ORGANISER_EMAIL address, and it is the reply_to whenever a trip has no organiser contacts left.
52. config.json holds timezone, reminder_days, reminder_hour, late_window_hours, guest_limit, link_days, session_days and club_contact, and config.json and templates.json are read once at startup, with the server refusing to start and printing a clear message if either is missing or invalid.
53. With AUTH=header, an X-Member-Email that belongs to no member is refused with 401, the first organiser still comes from ORGANISER_EMAIL, requests are accepted only from 127.0.0.1, and POST /login/request answers 404.
54. GET /export is organiser-only and returns one JSON file with format_version 1 holding members with emails and phones, trips, signups, waiting order, the audit log, sent-reminder marks and config, but no sessions or login links, and each export is logged.
55. When IMPORT_FILE is given but DATA_DIR already holds data, the server refuses to start with the message "DATA_DIR already contains data; use an empty folder to import."

## Round 3: the walkthrough

56. This server is always one club: it serves a single set of members, organisers, trips and settings, and a second group runs its own server with its own DATA_DIR and its own config.json.
57. When a member asks the organisers to export or erase their personal data, an organiser downloads it through GET /export, and erasing means the member is switched off as already decided and their email and phone are blanked while their name stays on past trips so the history of who went where is kept.
58. When the club later wants extra trip details such as a meeting point or difficulty, the organiser can add them to a trip without losing any existing trips or signups, and trips that lack the new details simply show them empty.
59. Members are contacted by email only for now, and every member gets every email, with no choice of channel and no text messages or push notifications.
60. When the club moves to the national association's single login, each existing member is matched by the email address they already have with the club, and a member whose address differs there has it corrected by an organiser so their past trips stay attached to the same person.
61. When an organiser changes a member's email address, the member keeps the same id, so every past signup and attendance stays on them.

## Round 3: how it is built

62. Every member has a permanent numeric id that is never reused and that all signups and history point to, so a changed or corrected email never detaches past trips from the person.
63. The API only grows: existing endpoints and fields keep their meaning, new fields are only added, and anything that would break the screens would be a new versioned path such as /v2/trips, with the old path kept working.

## Round 4: the walkthrough

64. When someone asks for a login link with no email address, or with text that is not an email address, the club answers 400 with the message "Please enter a valid email address."
65. When someone types " Mary@Example.com " to ask for a login link, the club finds the member registered as mary@example.com, ignoring capital letters and spaces.
66. When a member who has been switched off asks for a login link, the club answers 200 and sends no email, exactly as it does for a stranger.
67. The login email reads: "Hello Mary, use this link to log in to the Walking Club: https://club.example/login?token=Xk29fQ. The link works for 7 days and you can use it as often as you like. If you did not ask for it, you can ignore this email."
68. When someone opens a login link that is unknown or older than 7 days, the club answers 400 with "This login link is not valid or has expired. Please request a new one."
69. When a member who was switched off after a link was sent opens that link, the club answers 403 with "This membership has ended. Please contact the club at organiser@club.example."
70. When a request has no session, an unknown session or a session older than 90 days, the club answers 401 with "Please log in again with a new link."
71. When a member tries something only organisers may do, such as creating a trip, the club answers 403 with "Only organisers can do that."
72. When a request names a trip or member that does not exist, the club answers 404 with "There is no trip with that number." or "There is no member with that number."
73. GET /trips lists only trips that have not started, soonest first, and adding ?include_past=1 puts the trips that have started after them, most recent first.
74. GET /me/signups follows the same rule as GET /trips: upcoming trips only, soonest first, and ?include_past=1 adds the past ones.
75. A trip that has started but not finished counts as past, because the club has no end time for trips.
76. Every trip shows places_free (places minus places_taken, never below 0) and starts_at_local such as "2027-05-01 09:00", next to starts_at exactly as it was sent.
77. A member's own status in me looks like {"status": "going", "guest_name": "Tom Smith"}, {"status": "waiting", "position": 2}, {"status": "offered", "position": 2, "offer_until": "2027-05-01T08:00:00Z"} or {"status": "none"}.
78. Trip contacts are shown to organisers only, as a list of member ids, and members never see them.
79. When a member signs up with a guest_name that is empty or only spaces, the club treats it as no guest.
80. When a member signs up with a guest_name longer than 100 characters, the club answers 400 with "A guest's name can be at most 100 characters."
81. When the guest limit is raised above one, extra guests are sent as guest_names, a list of names, and guest_name keeps working for a single guest.
82. When a member brings more guests than the limit, the club answers 400 with "You can bring 1 guest on a trip.", showing the current limit.
83. When a member who is already going signs up again with a different guest, the club answers 200 with their current status and the message "You are already going. To change your guest, drop out and sign up again."
84. When a member signs up for a free place, the reply is {"status": "going", "message": "You are going on Ben Nevis Day Walk."}.
85. The signup email reads: "Hello Mary, you are going on Ben Nevis Day Walk, which starts on Saturday 1 May 2027 at 09:00. To drop out, log in at https://club.example and press Drop out on the trip page, or reply to this email."
86. The waiting list email reads: "Hello Mary, Ben Nevis Day Walk is full, so you are on the waiting list at position 2. We will email you if a place opens."
87. A member and guest waiting together count as one position, because the list counts people who signed up and not seats.
88. When an organiser signs someone up with a member_id that is unknown or switched off, the club answers 404 with "There is no active member with that number."
89. When a member sends a member_id that is not their own, the club answers 403 with "You can only sign yourself up or drop yourself out."
90. The email for a place that opens inside the late window reads: "Hello Mary, a place has opened on Ben Nevis Day Walk, which starts on Saturday 1 May 2027 at 09:00. Places go to whoever accepts first. To take it, log in at https://club.example and press Accept on the trip page. If someone else is quicker, you stay on the waiting list."
91. When several places open at the same moment, each waiting person gets one email for them all and not one per place.
92. When a waiting member accepts a free place, the reply is 200 {"status": "going", "message": "You are going on Ben Nevis Day Walk."} and they get the signup email.
93. When a place is taken by an accept, the other waiting people are sent no further email and find out only if they try to accept.
94. When a member who is not on the waiting list presses accept, the club answers 409 with "You are not on the waiting list for this trip."
95. When a waiting member presses accept and no place is open, the club answers 409 with "There is no place to accept on this trip right now."
96. When a waiting member presses accept on a place held for someone else, the club answers 409 with "This place is being held for someone else until 14:00 on 30 April."
97. When a pair accepts and only one place is open, the member takes the place alone and sees "You are going, but only one place was free so your guest is not coming."
98. The email for a held place is titled "A place is held for you on Ben Nevis Day Walk" and says "This place is yours until 14:00 on 30 April. Log in at https://club.example and press Accept on the trip page."
99. When a member does not accept a held place in time, they stay on the waiting list in the same position, get no email, and the place goes to the next person.
100. When a waiting member drops out, the club answers 200 and emails "You've left the waiting list for Ben Nevis Day Walk", and everyone behind moves up one position with no email.
101. When a member who is not signed up drops out, the reply is 200 {"status": "none", "message": "You were not signed up for this trip."} and no email is sent.
102. When a going member drops out, the reply is {"status": "none", "message": "You have dropped out of Ben Nevis Day Walk. Your place will be offered to the waiting list."}.
103. The dropout email adds: "If you change your mind you can sign up again; if the trip is full you will join the end of the waiting list."
104. When a member drops out and signs up again, they go to the back of the waiting list and do not get their old place back.
105. The reminder is titled "Reminder: Ben Nevis Day Walk starts on Saturday 1 May at 09:00" and says "Hello Mary, you are going on Ben Nevis Day Walk." before the drop-out line.
106. When a trip's start time is moved, each person going gets a new reminder at the new reminder time, even if they were reminded for the old time, so each start time is reminded once.
107. When only a trip's title changes, the email reads "Trip changed: Ben Nevis Day Walk is now called Ben Nevis Summit Walk", and when only the places change, no "trip changed" email is sent.
108. When an organiser changes or cancels a trip that has started, the club answers 409 with "This trip has already started, so it cannot be changed."
109. When an organiser changes a cancelled trip, the club answers 409 with "This trip has been cancelled."
110. When an organiser cancels a trip that is already cancelled, the club answers 200, changes nothing and sends no second round of emails.
111. The cancellation email reads: "Hello Mary, Ben Nevis Day Walk on Saturday 1 May 2027 at 09:00 has been cancelled."
112. When an organiser creates a trip with an empty title or one over 100 characters, the club answers 400 with "A trip needs a title of 1 to 100 characters."
113. When an organiser gives places that are not a whole number from 1 to 500, the club answers 400 with "Places must be a whole number from 1 to 500."
114. When an organiser gives a start time that is in the past, the club answers 400 with "The start time must be in the future."
115. When an organiser gives a start time with no time zone or in a different shape, the club answers 400 with "The start time must look like 2027-05-01T08:00:00Z."
116. When an organiser sends PATCH /trips/{id} with a field the club does not know, the club answers 400 with "You can only change title, starts_at, places and contacts."
117. When an organiser puts someone in a trip's contacts who is not a current organiser, the club answers 400 with "Contacts must be current organisers."
118. When an organiser adds a member with a blank name, the club answers 400 with "Please give the member's name."
119. When an organiser adds a member whose phone has anything but digits, spaces, + - and brackets, the club answers 400 with "A phone number can only use digits, spaces, + - and brackets."
120. When an organiser adds an address that belongs to a switched-off member, the same member comes back with the same id and history, and the reply is 201 {"id": 7, "returning": true}.
121. The welcome email is titled "Welcome to the Walking Club" and says "Hello Mary, an organiser has added you to the club. Log in here: https://club.example/login?token=Xk29fQ".
122. When an organiser changes a member's email, the reply is the member's full record with past_trips, such as 9, and the new address gets a login link titled "Your Walking Club login address has changed".
123. When a member tries to change their own email or organiser setting at PATCH /me, the club answers 403 with "Only an organiser can change that. Please ask one."

## Round 5: how it is built

124. The AUTH environment variable takes the value "link" or "header", defaults to "link", and any other value makes the server refuse to start with one plain line.
125. The MAIL_SENDER environment variable names a Python module that sits beside server.py and offers send(message), and its default is "outbox_sender", which writes the outbox files.
126. The IMPORT_FILE environment variable holds the path of an export file and is unset by default.
127. The file config.json sits beside server.py, ships with every key filled in, and its defaults are club_name "Walking Club", timezone "Europe/London", reminder_days 2, reminder_hour 9, late_window_hours 24, guest_limit 1, link_days 7, session_days 90, claim_hours 24, empty_place_alert_hours 6 and login_requests_per_hour 3.
128. The config.json key club_contact has no default value written in the file, and when it is left out the server uses the ORGANISER_EMAIL address.
129. When config.json has a key the server does not know, a value of the wrong type, or a time zone the system does not know, the server prints one plain line and exits.
130. Each email wording is a text file at templates/<kind>.txt, whose first line is "Subject: ...", followed by a blank line and then the body.
131. Template files use the placeholders {name}, {title}, {when}, {position}, {link}, {until}, {club_name} and {guest}, and the server refuses to start when a template file is missing or uses a placeholder that does not exist.
132. Besides the kinds already listed, the server sends mail of kind "offer" for a place opened in the late window, "held" for a place held for one person, "offer_gone" when an offered place is taken, "left_waitlist" when a waiting member drops out, "empty_place" for the alert to trip contacts, and "address_changed" for a changed login address.
133. The kind "removed" from the list is never sent, because a member who is switched off gets no email, so it has no template.
134. The message handed to send() is a dict with the keys to, subject, body, kind and reply_to, where reply_to is a list of addresses.
135. Outbox files are named like 000123-signup.json, with a six-digit counter that only goes up, and each holds to, subject, body, kind and reply_to.
136. When send() raises an error, the action that caused the mail still stands and the mail is appended to DATA_DIR/mail_failures.json as {"at", "to", "subject", "kind", "error"}.
137. GET /mail/failures may be called by organisers only and answers 200 {"failures": [ ... ]} with the oldest first.
138. Every refused call answers a JSON body of exactly {"message": "This trip has been cancelled."}, with the status code carrying the kind of refusal and no other fields.
139. When a request names a path or method the server does not have, it answers 404 {"message": "There is no such page."}.
140. When a request body is not valid JSON, or is over 10 KB, the server answers 400 {"message": "The request body must be valid JSON of at most 10 KB."}.
141. POST /login/request always answers 200 {"message": "If that address belongs to a member, a login link is on its way."}, whether or not mail was sent.
142. A login token is 32 characters from secrets.token_urlsafe(24), and a session is 43 characters from secrets.token_urlsafe(32).
143. GET /members may be called by organisers only and answers 200 {"members": [ ... ]} in id order, switched-off members included.
144. GET /members/{id} may be called by organisers only and answers 200 with one member record.
145. A member record has id, email, name, phone, organiser, active and past_trips, where past_trips counts trips that have started and that the member was going on.
146. GET /me answers 200 with the caller's own member record, and PATCH /me answers 200 with the updated record.
147. DELETE /members/{id} answers 200 {"message": "The member has been switched off."}.
148. Every trip adds to the contract's fields: places_free, starts_at_local, cancelled, and me, which holds the member's own status object, and organisers' own me is {"status": "none"} unless they signed up.
149. On a trip read by a member who has a place, going is a list of strings such as "Mary O.", and for any other member the going field is left out.
150. On a trip read by an organiser, each going entry is {"member_id", "name", "phone", "guest_name"}, each waiting entry is the same plus "position", and the trip also carries contacts and offers, a list of {"member_id", "until"} for held places.
151. GET /trips and GET /me/signups both answer 200 {"trips": [ ... ]}.
152. POST /trips/{id}/signup takes {"guest_name", "guest_names", "member_id"}, all optional, and a waiting answer is {"status": "waiting", "position": 2, "message": "..."}.
153. POST /trips/{id}/dropout takes {"member_id"} when optional and POST /trips/{id}/accept takes {"member_id"} the same way, and both answer {"status", "message"}.
154. GET /log may be called by organisers only, answers 200 {"log": [ ... ]} oldest first, and its action words are "trip_created", "trip_changed", "trip_cancelled", "signed_up_for", "dropped_out_for", "member_added", "member_changed", "member_switched_off" and "export".
155. All data lives in DATA_DIR as members.json, trips.json with each trip's signups and waiting order inside it, sessions.json, links.json, reminders_sent.json, log.json, mail_failures.json and counters.json, each written to a temporary file in the same folder, fsynced and renamed with mode 600.
156. counters.json holds the next member id, trip id and outbox number, so no id is ever reused after a restart.
157. One Store class in server.py reads and writes those files under a single lock, and every sign-up, drop-out, accept and reminder runs inside that lock so twenty simultaneous sign-ups for the last place give exactly one going.
158. The HTTP server is ThreadingHTTPServer bound to 127.0.0.1, and one background thread checks reminders, expired holds and empty-place alerts every 0.5 seconds.
159. GET /export answers 200 with one JSON object holding format_version 1, members, trips, log, reminders_sent, mail_failures and config, and a Content-Disposition header naming the file "club-export.json".
160. When IMPORT_FILE is given and DATA_DIR is empty, the server loads members, trips, log, reminders_sent, mail_failures and config from it, keeps every id, resets the counters above the highest id, and starts with no sessions or login links.
161. When the import file is not valid JSON, has a format_version other than 1, or lacks a section, the server prints one plain line and exits without writing anything.
162. Tests are in tests/test_server.py using only unittest, each starting a real server on a free port with a temporary DATA_DIR and moving the clock by rewriting now.txt.
163. The tests cover login links and sessions, the rate limit, waiting order and promotion, the late-window accept rule, guests, holds, reminders sent exactly once across a restart and a clock jump, a server killed mid-run, twenty concurrent sign-ups, export followed by import, failed mail, and that every refusal message is four or more words, ends with a full stop and has no underscore.
