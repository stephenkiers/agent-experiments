# The proposal, as the client read it

## Round 1: the walkthrough

1. When someone who is not a member asks for a login link, the reply is 200 "If that address belongs to a member, a login link is on its way." and no email is sent, so nobody can find out who is a member.
2. When a member asks for a login link, they get an email with the subject "Your Walking Club login link" and a link like https://club.example/login?token=abc123.
3. A login link works once and for 15 minutes, and after that the reply is 400 "This login link has expired or was already used. Please request a new one."
4. Each email address can ask for 5 login links per hour and each IP address for 20 per hour, and past that the reply is 429 "Too many login requests. Please try again later."
5. A session lasts 30 days, and after that any call gets 401 "Your session has expired. Please log in again."
6. GET /trips shows every trip, past and upcoming, oldest first, and a cancelled trip stays in the list with "cancelled": true.
7. Each trip a member sees carries their own status as "my_status": "going", "waiting" with a "position", or "none", and there is no separate "my signups" list.
8. Regular members see only the counts "places" and "places_taken" and never other members' names, phone numbers or emails, and only organisers see the going and waiting lists.
9. When a member signs up for a trip with a free place, the reply is {"status": "going"} and they get an email with the subject "You're going on <trip title>".
10. When a member signs up for a full trip, the reply is {"status": "waiting", "position": 2} (for example) and they get an email with the subject "You're on the waiting list for <trip title> (position 2)".
11. When a member signs up while already going or waiting, or drops out while not signed up, the reply is 200 with their current status, nothing changes and no email is sent.
12. When a member who is going or waiting drops out, the reply is 200 and they get an email with the subject "You've dropped out of <trip title>".
13. When a member tries to sign up or drop out of a trip that has already started, the reply is 409 "This trip has already started.", and for a cancelled trip it is 409 "This trip has been cancelled."
14. There is no signup deadline before the start, so signing up and dropping out stay open until the trip starts.
15. When a place frees up on a full trip, the first person waiting is moved to going straight away with no confirmation step, and gets an email with the subject "A place has opened up on <trip title> - you're going".
16. Promotion is strictly first come, first served, and there are no priority members and no limits on trips per member.
17. When a member drops out just before the start, it is handled exactly like any other dropout, with no warning to the member.
18. Organisers get no emails about signups, dropouts or full trips, and only members get emails.
19. When an organiser raises a trip's places, the people waiting are moved to going in order, one per new place, and each gets the "A place has opened up" email.
20. When an organiser lowers a trip's places below the number already going, the change is refused with 409 "6 people are already going, so places cannot go below 6." (for example) and nobody loses their place.
21. When an organiser changes a trip's title or start time, everyone going or waiting gets an email with the subject "<trip title> has changed" that gives the new title and time.
22. When an organiser changes a trip's start time, the reminder moves to the new time, and it is sent again even if one was already sent for the old time.
23. When an organiser cancels a trip, everyone going or waiting gets an email with the subject "<trip title> is cancelled", and no reminder is sent for that trip.
24. A reminder goes out 24 hours before the trip starts, only to members who are going, with the subject "Reminder: <trip title> starts tomorrow".
25. When a trip is created, rescheduled, signed up for or promoted into inside those 24 hours, or the clock jumps past the reminder time, each member who is going and has not yet had a reminder for that start time gets one straight away, as long as the trip has not started.
26. When an organiser adds a member, the member gets an email with the subject "Welcome to the Walking Club" that contains a login link.
27. Member emails are unique ignoring upper and lower case, so adding an email that exists gets 409 "A member with that email already exists.", while the email of a removed member can be added again.
28. An organiser can make another organiser by adding a member with "organiser": true, and there is no endpoint to demote one yet.
29. An organiser cannot remove themselves or the last remaining organiser, and the reply is 409 "The last organiser cannot be removed."
30. When an organiser removes a member, that member's sessions end, their places on future trips are cancelled with the waiting people promoted, and they get an email with the subject "Your membership has ended".
31. After a member is removed, their name, email and phone are erased and past trips show them only as "Former member".

## Round 1: how it is built

32. All data is kept as JSON files under DATA_DIR behind one small storage layer that a database could replace, trips are records that can take extra fields later, and every write goes to a temporary file that is then renamed so a crash cannot leave a half-written file.
33. Login tokens and sessions are stored only as SHA-256 hashes, and every data file is readable only by the server's user (mode 0600).
34. Mail goes through one sender interface that today writes outbox files with to, subject, body and kind ("login", "welcome", "signup", "waiting", "promoted", "dropout", "changed", "cancelled", "removed", "reminder"), and an SMTP or API sender can replace it later.
35. Email wording is fixed text in the code, and emails contain only the trip title, time and the recipient's own status, never anyone else's details.
36. A background thread checks the clock (DATA_DIR/now.txt, or the real time if absent) every second and sends due reminders, and each reminder is recorded as sent before its file is written, so a restart never sends one twice and no pending reminder is lost.
37. Settings are constants at the top of server.py, namely 15 minutes for login links, 30 days for sessions, 24 hours for reminders and the two login rate limits, plus the ORGANISER_EMAIL, PORT and DATA_DIR environment variables.
38. Email must be a valid address of at most 254 characters, name 1 to 100 characters, phone optional and at most 30 characters of digits, spaces, plus and dashes, and request bodies over 16 KB get 413.
39. Every sent email and every error is also appended to DATA_DIR/server.log, and outbox files are never deleted automatically.
40. Sessions are sent as a Bearer token, and a call with a missing or unknown session gets 401, while a member calling an organiser-only endpoint gets 403.

## Round 2: the walkthrough

41. The first version builds sign-up, drop-out, the waiting list, late offers with accept, reminders, guests, the committee role, member settings and email wording in templates, and text messages, delivery and open tracking, CSV import, repeating or copied trips, calendar files and log filtering wait for a later version.
42. When a member signs up with {"guests": 1}, the member and the guest take 2 places, and the guest is only a count with no name.
43. Each member may bring at most 1 guest unless the club sets another guest_limit, and asking for more gets 400 "You can bring at most 1 guest."
44. When a place frees up inside the last 24 hours, every waiting member whose booking fits is emailed an offer that stays open for 12 hours (claim_hours).
45. When one member accepts an offer, all other offers end at once and the others are emailed "The place on <trip title> has been taken", and if nobody accepts within 12 hours the place stays free and the first waiting member to accept before the trip starts still gets it.
46. When a member's membership expiry date has passed, they can still log in, keep the places and waiting spots they hold and keep getting emails about them, and signing up gets 403 "Your membership has expired. Please contact the club."
47. An organiser sets the expiry date when adding or editing a member, and a member with no date never expires.
48. An organiser makes a committee member by adding a member with "role": "committee", and committee sees full names in the going and waiting lists but never phone numbers or email addresses.
49. A member's name is shown to others going by default, a member who hides it still counts in the numbers other members see and is still visible to organisers and committee, and a waiting member skipped because of their own "no offers within N days" setting keeps their place in the queue for the next free place.

## Round 2: how it is built

50. Organisers change a member's settings with PATCH /members/{id}, members change their own name, phone, hide-name choice, reminder days and offer cut-off with PATCH /me, and only an organiser can change a member's email.
51. The reply_to of a trip email is the trip's optional "contacts" list, then club_contact if that is empty, then the organiser who created the trip, and those addresses are shown to every member who receives the mail.
52. Because organisers get no email, empty_place_alert_hours is left out of the first version and instead an organiser's view of a trip carries "empty_places_soon": true when places are free inside that many hours.
53. An email counts as delivered when its outbox file is written, and "opened" is not tracked because plain-text mail has no way to show it.
54. When the mail sender raises an error, the email stays queued and is retried every 60 seconds until it is sent, and each failure is written to server.log.
55. When config.json leaves a key out, the defaults are timezone UTC, reminder_days 2, reminder_hour 9, late_window_hours 24, guest_limit 1 and claim_hours 12, times in mail read like "Sat 1 May 2027, 08:00", config.json and templates/ are read only at start, and a template with an unknown placeholder or a missing file falls back to the built-in wording with a warning in server.log.

## Round 3: the walkthrough

56. When a member asks for their own data, an organiser exports it for them as one JSON file listing their name, email, phone, settings, and every trip they went on, waited for or dropped out of.
57. When a member asks to be erased, an organiser answers that the club keeps trip history as decided, so nothing is erased and the member stays listed on past trips as they were.
58. When a member has left the club for good, their details stay as they are and are not anonymised after any number of years.
59. When a trip is free, as all trips are in this version, members are never asked for payment, and no refund or no-show record is kept.
60. When mail to a member bounces or is reported as spam, the mail is recorded as failed and shown to organisers in GET /mail/failures, and later mail to that member is still sent.
61. When the club has 2,000 members and many trips open at once, a sign-up still gets its reply within 1 second, and two members never get the same last place.

## Round 3: how it is built

62. Moving to another machine or a database is a one-off job done with the server stopped: all of DATA_DIR is copied, or loaded into the new database through the storage layer, and a short downtime is accepted, with no live switchover.
63. Whoever runs the club restarts the server with `python3 server.py` and the same DATA_DIR, the server picks up reminders and mail on start without losing or repeating any, and a copy of the whole DATA_DIR is taken every night and kept for 30 days.

## Round 4: the walkthrough

64. Every refused call carries a JSON body of the form {"error": "<the message>"}, for example {"error": "There is no such trip."}.
65. When a request body is not valid JSON, the reply is 400 "The request body is not valid JSON."
66. When someone asks for a login link with something that is not an email address, such as "mary@", the reply is 400 "Please give a valid email address."
67. When a member who has been switched off asks for a login link, the reply is the same 200 that non-members get and no email is sent.
68. When someone opens a login link that never existed, is older than 7 days, or belongs to a switched-off member, the reply is 400 "This login link is not valid or has expired. Please request a new one."
69. When a member asks for a new login link while an earlier one is still inside its 7 days, the earlier link keeps working.
70. A member logs out with POST /logout, the reply is 200, only that one session ends, and the member's sessions on other phones stay valid.
71. When a call carries a session that is unknown, logged out, or belongs to a switched-off member, the reply is 401 "Your session is not valid. Please log in again."
72. An organiser creates a trip with title, starts_at, places and meeting_point, and the reply is 201 {"id": 7}.
73. When a trip's title is not 1 to 100 characters, the reply is 400 "The title must be 1 to 100 characters."
74. When a trip's meeting_point is missing or longer than 200 characters, the reply is 400 "Please say where to meet, in up to 200 characters."
75. When a trip's places is not a whole number from 1 to 500, the reply is 400 "A trip needs between 1 and 500 places."
76. When starts_at is not a time like 2027-05-01T08:00:00Z, the reply is 400 "starts_at must be a time like 2027-05-01T08:00:00Z."
77. When a trip is created with a start time that has already passed, the reply is 400 "A trip must start in the future."
78. When an organiser moves a trip's start to a time that has already passed, the reply is the same 400 "A trip must start in the future."
79. When anyone asks for a trip number that does not exist, the reply is 404 "There is no such trip."
80. A trip, wherever it is returned, also carries "meeting_point", "cancelled" and "cancel_reason" (null until cancelled), and organisers also see "contacts" as a list of {"member_id", "name"}.
81. When an organiser sets a trip's contacts to a number that is not an active organiser, the reply is 400 "Contacts must be active organisers."
82. When an organiser changes a trip's title, start time or meeting point, everyone going or waiting gets the "<trip title> has changed" email listing the new title, date, time and meeting point, and a change to only places or contacts sends no such email.
83. When an organiser sends a change that matches what the trip already has, the reply is 200 and no email is sent.
84. When an organiser changes a trip that has already started or been cancelled, the reply is 409 "This trip has already started." or 409 "This trip has been cancelled."
85. When an organiser gives a cancel reason longer than 500 characters, the reply is 400 "The reason can be at most 500 characters."
86. When an organiser cancels a trip that is already cancelled, the reply is 200 and nobody is emailed a second time.
87. When a trip is cancelled with the reason "The leader is ill.", the email has the line "Reason: The leader is ill." and every member sees that reason in "cancel_reason"; with no reason given, the email has no such line.
88. GET /trips accepts from and to, for example GET /trips?from=2027-05-01T00:00:00Z&to=2027-06-01T00:00:00Z, and a trip is listed when its start is at or after from and before to.
89. When from or to is not a time like 2027-05-01T00:00:00Z, the reply is 400 "from and to must be times like 2027-05-01T00:00:00Z."
90. Past trips are listed when the call has include_past=true or a from earlier than now, and they stay in the same soonest-first order.
91. A name shown to other members is the first word of the name plus the first letter of the last word, so "Mary O'Brien" shows as "Mary O." and a one-word name shows as it is.
92. A guest appears in the going list of a member who has a place as its own entry, for example {"name": "Tom R. (guest)"}.
93. A member who is waiting or offered a place sees "going_count" instead of names, and an offered member's "me" is {"status": "offered"} with no position.
94. In an organiser's view each going entry also has "guest_name", "guest_email" and "turned_up" (true, false or null), and each waiting entry has "guest_name" and "places_needed".
95. When a sign-up carries a guest_name that is empty or longer than 100 characters, the reply is 400 "Your guest's name must be 1 to 100 characters."
96. When a booking with a guest needs more places than the trip has in total, the reply is 400 "This trip has only 1 place, so you cannot bring a guest."
97. When one place is free and the first person waiting needs two, a member who signs up alone takes the free place at once and the booking for two keeps waiting.
98. When a trip has been lowered below the number going, a member who signs up joins the waiting list at the next position.
99. The going email says: "Hello Mary, you're going on Spring Ridge Walk on Sat 1 May 2027 at 08:00. Meet at: Car park by St Anne's church. To drop out, use the Drop out button on the trip page."
100. When a member with a place brings a guest who has an email address, the guest gets an email with the subject "You're a guest on <trip title>" naming the member who put them down.
101. A guest with an email address gets the same changed, cancelled and reminder emails as the member, and gets "Your place on <trip title> has ended" when the booking ends.
102. When an organiser signs a member up or drops them out, the call carries "member_id", the member's email has the line "An organiser, Alex Kemp, did this for you.", and without "member_id" an organiser acts for themselves.
103. When a member who is not an organiser sends a "member_id" that is not their own, the reply is 403 "Only organisers can act for another member."
104. When an organiser signs up a member who has been switched off, the reply is 409 "That member has been switched off."
105. A member takes their guest off a trip with DELETE /trips/{id}/guest, the reply is 200, the member keeps their own place, and they get an email with the subject "Your guest has been taken off <trip title>".
106. When a member with no guest on that trip takes a guest off, the reply is 200 and nothing changes.
107. When a member who stays on the waiting list moves up because someone ahead left, they get an email with the subject "You've moved up to position 1 on <trip title>".
108. The late offer email has the subject "A place has opened up on <trip title> - first to accept gets it" and says the place goes to whoever accepts first.
109. When a member accepts a place that someone else has just taken, the reply is 409 "That place has already been taken." and the member stays on the waiting list.
110. When a member who has no offer tries to accept, the reply is 409 "No place is on offer to you on this trip."
111. When a member who is already going accepts again, the reply is 200 {"status": "going"} and nothing changes.
112. When two places are free inside the last 24 hours, two accepts can succeed one after the other, and only people whose booking no longer fits get the "has been taken" email.
113. When an organiser moves a trip's start so that it is no longer inside the last 24 hours, open offers end and the free places go to the waiting people in order with the usual "A place has opened up" email.
114. The empty-place email to the trip's contacts has the subject "Empty places on <trip title>: 3 still free", is sent even if the trip never filled, and goes at most once for each start time.
115. The reminder says: "Hello Mary, <trip title> starts on Sat 1 May 2027 at 08:00. Meet at: Car park by St Anne's church. If you can't come, please drop out now so someone else can have your place."
116. When an organiser adds a member whose address belongs to a switched-off member, the reply is 201 with that member's old id, their name and phone are updated, and the welcome email is sent.
117. When an organiser removes a member who does not exist the reply is 404 "There is no such member.", and when the member is already switched off the reply is 200 and nothing changes.
118. An organiser sets a membership expiry as "expires_on": "2027-12-31", the member can still sign up through that whole day in club time, and a wrongly written date gets 400 "expires_on must be a date like 2027-12-31."
119. An organiser marks attendance with POST /trips/{id}/attendance and {"member_id": 12, "turned_up": false}, and a member's count of trips missed is the number of trips where an organiser marked them false.
120. When an organiser marks attendance before the trip starts, the reply is 409 "This trip has not started yet.", and for someone who had no place the reply is 409 "That member did not have a place on this trip."
121. Every email ends with the line "https://club.example/m/<mail id>", a member opening it makes the screens call POST /mail/{id}/opened, and organisers see per member each mail's kind, subject, delivered and opened time.
122. GET /mail/failures lists each failed mail as {"id", "to", "subject", "kind", "error", "failed_at"}, newest first, and is for organisers only.
123. GET /export returns all members, trips, bookings, mail records and config values as one JSON file for organisers, leaves out sessions and login links so everyone logs in again, and a new server given IMPORT_FILE stops with one plain line if its DATA_DIR already holds club data.

## Round 5: how it is built

124. Data is kept as JSON files in DATA_DIR/store/ (members.json, trips.json, bookings.json, mail.json, logins.json, sessions.json, counters.json), and every write goes to a temporary file in the same folder, is flushed to disk, and is then renamed over the old file with mode 0600.
125. One lock around each change makes sign-ups, accepts and drop-outs happen one at a time, so exactly one member gets the last place and the files are written before the reply is sent.
126. Every id (member, trip, mail) is a whole number that starts at 1 and counts up, and ids are never reused.
127. The environment variables are PORT, DATA_DIR, ORGANISER_EMAIL, MAIL_SENDER (a Python module name, default "outbox", the built-in module that writes the outbox files) and IMPORT_FILE (a path, default unset).
128. The club's values live in DATA_DIR/config.json, a JSON object whose keys are all optional, and a missing file is the same as {}.
129. The config.json defaults are club_name "Walking Club", timezone "Europe/London", reminder_days 2, reminder_hour 9, late_window_hours 24, guest_limit 1, empty_place_alert_hours 6, claim_hours 24 and club_contact equal to ORGANISER_EMAIL.
130. Two further config.json keys are login_link_days (default 7) and session_days (default 90), and a third, login_requests_per_hour (default 3), limits login links per address per hour.
131. When config.json is not valid JSON, has an unknown key, has a value of the wrong type, or names an unknown time zone, the server prints one plain line such as "config.json: timezone 'Mars/Base' is not a known time zone." to standard error and exits with status 1.
132. Email wording lives in templates/<kind>.txt beside server.py, with the subject on the first line as "Subject: ...", then one blank line, then the body.
133. The template kinds are login, welcome, signup, waiting, promoted, moved_up, offer, taken, dropout, changed, cancelled, reminder, guest_added, guest_ended, guest_removed and empty_places.
134. Placeholders in templates are written {member_name}, {trip_title}, {starts_at}, {meeting_point}, {position}, {reason_line}, {organiser_line}, {login_link}, {places_free} and {club_name}, and each template may use only the ones that apply to its kind.
135. All templates are read and checked at start, and a missing file or an unknown placeholder stops the server with one plain line naming the file, so there is never a silent fallback.
136. After the template body, the server adds the final line "https://club.example/m/<mail id>" to every email, so that line is not part of any template.
137. Every outbox file is named <mail id>.json and holds id, to, subject, body, kind and reply_to (a list of addresses, empty when there are no contacts).
138. A mail module given in MAIL_SENDER must provide send(message), where message is a dict with the same keys as the outbox file, and an exception from it marks that mail failed without undoing the action that caused it.
139. Each mail record in mail.json holds id, member_id, to, subject, kind, created_at, delivered_at (null if failed), opened_at (null until opened), error (null unless failed) and failed_at (null unless failed).
140. Every refused call has the body {"message": "<a full plain sentence>"}, with status 400 for bad input, 401 for a missing or invalid session, 403 for the wrong role, 404 for something that does not exist, 409 for a conflict and 413 for a body over 16 KB.
141. A successful call that has nothing else to return replies {"ok": true}, except POST /login/request, which replies {"message": "If that address belongs to a member, a login link is on its way."}.
142. POST /logout and POST /mail/{id}/opened are open to any logged-in member, and the second one only for mail addressed to that member, otherwise 404 "There is no such mail.".
143. POST /trips takes title, starts_at, places and meeting_point, plus an optional contacts list of member ids, and PATCH /trips/{id} takes any of those same fields.
144. POST /trips/{id}/cancel takes an optional {"reason": "..."}, and an empty body is allowed.
145. POST /trips/{id}/signup takes {} or any of member_id (organisers only), guest_name and guest_email, and POST /trips/{id}/dropout takes {} or member_id (organisers only).
146. The replies of signup, dropout and accept are always {"status": "going" | "waiting" | "none"}, with "position" added when waiting, so a drop-out replies {"status": "none"}.
147. The trip fields added to the contract's list are meeting_point, cancelled, cancel_reason and me, plus going and going_count for members as already described, and for organisers contacts, going (with guest_name, guest_email and turned_up) and waiting (with guest_name and places_needed).
148. POST /members takes email, name, phone, organiser and an optional expires_on, and PATCH /members/{id} (organisers only) takes any of name, phone, email, organiser and expires_on, where a null expires_on means the member never expires.
149. GET /members is for organisers only and replies {"members": [ {"id", "name", "email", "phone", "organiser", "active", "expires_on", "last_login_at", "trips_missed"} ]} in order of id, with switched-off members included.
150. GET /members/{id} is for organisers only, replies with that one member in the same fields, and gives 404 "There is no such member." for an unknown id.
151. GET /members/{id}/mail is for organisers only and replies {"mail": [ {"id", "kind", "subject", "delivered_at", "opened_at"} ]}, newest first.
152. GET /members/{id}/data is for organisers only and replies with one member's name, email, phone, expires_on and one entry per trip they went on, waited for or dropped out of, each {"trip_id", "title", "starts_at", "outcome": "going" | "waiting" | "dropped_out", "turned_up"}.
153. GET /me is for any logged-in member and replies with their own id, name, email, phone, organiser, expires_on and trips_missed.
154. All times are stored as UTC ISO 8601 strings ending in Z, converted to club time (the config timezone, through zoneinfo) only when written into email text as 24-hour HH:MM, for example "Sat 1 May 2027, 08:00".
155. A background thread checks the clock every 0.5 seconds for due reminders, the empty-place alerts and moved-up clock jumps, and marks each one done in the store file before the mail is written, so a restart never repeats one and never drops one.
156. Login tokens and session tokens are made with secrets.token_urlsafe(32) and only their SHA-256 hashes are stored.
157. Each line of DATA_DIR/server.log is a JSON object with at, level, member_id (or null), kind and text, covering every mail sent and every refusal, and nothing in it is rotated or deleted by the server.
158. GET /export is for organisers only and replies one JSON object {"version": 1, "exported_at", "config", "members", "trips", "bookings", "mail", "failed_mail", "log"}, with each trip's bookings listed in waiting order and sessions and login links left out.
159. When IMPORT_FILE names a file saved from GET /export, the server loads it into an empty DATA_DIR before it starts listening, and when DATA_DIR already holds club data or the file is not a version 1 export it prints one plain line and exits with status 1.
160. Importing the file keeps all ids, bookings in their waiting order, reminders already sent and mail records, and it does not write new outbox files or send any mail.
161. The tests are a Python unittest suite in tests/ that starts server.py on a free port with a fresh DATA_DIR, moves the clock by rewriting now.txt, and reads the outbox files.
162. The tests cover login and logout, who sees which trip fields, sign-up, waiting, drop-out, the late-window accept race, guests, reminders sent once after restart, trip changes and cancel reasons, member switch-off, attendance, mail failures and opens, and an export followed by an import into a fresh server.
