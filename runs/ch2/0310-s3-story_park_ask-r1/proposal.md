# The proposal, as the client read it

## Round 1: the walkthrough

1. When a member types their email address to log in, they receive an email with the subject "Your club login link" containing a link like https://club.example/login?token=k3j9x2.
2. A login link works once and expires after 30 minutes, and the session it creates lasts 30 days before the member must ask for a new link.
3. When an email address that belongs to no member asks for a login link, the reply is the same 200 as for a member and no email is sent, so nobody can find out who belongs to the club.
4. When the same email address has asked for 5 login links within one hour, the 6th request gets a 429 reply saying "Too many login requests, try again in an hour" and no email is sent.
5. The trip list shows upcoming trips and cancelled trips that have not yet reached their start time, with cancelled ones marked "cancelled": true, and it hides trips that have already started.
6. The trip list has no filters and no pages, and each trip carries the asking member's own status, such as "going" or "waiting" with a position.
7. A member sees only how many places are taken, for example 8 of 12, while only organisers see the names and phone numbers of the people going and waiting.
8. When a member signs up for a trip with a free place, they get status "going" and an email with the subject "You're going on Ridge Walk".
9. When a member signs up for a full trip, they join the end of the waiting list, get status "waiting" with position 3, and receive an email with the subject "You're on the waiting list for Ridge Walk (position 3)".
10. When a member signs up for a trip they are already on, or drops out of a trip they are not on, the reply is a 200 showing their current status and no email is sent.
11. When a member tries to sign up for a trip that has started or been cancelled, they get a 409 saying "This trip has already started" or "This trip is cancelled", and drop-outs are refused after the start in the same way.
12. There is no cutoff before the start, so a member can sign up or drop out right up to the minute the trip begins.
13. When a going member drops out of a full trip, the first waiting person gets the place automatically, with no confirmation step, and an email with the subject "A place opened up on Ridge Walk: you're going".
14. When someone ahead on the waiting list drops out, the people behind quietly move up one position and are not emailed about it.
15. When a member who dropped out signs up again, they are treated as a fresh sign-up and go to the end of the waiting list if the trip is full.
16. When an organiser raises a trip's places from 12 to 15, the first 3 waiting people are promoted in order and each gets the "you're going" email.
17. When an organiser lowers a trip's places below the number already going, the change is refused with a 409 saying "10 people are already going, so places cannot be fewer than 10", and nobody is moved.
18. A trip must have at least 1 place, and a new trip or a new start time must be in the future, otherwise the organiser gets a 400 explaining which value is wrong.
19. When an organiser changes a trip's title or start time, everyone going and everyone waiting gets an email with the subject "Ridge Walk has changed" listing the new title and time.
20. When an organiser cancels a trip, everyone going and everyone waiting gets an email with the subject "Ridge Walk is cancelled", further sign-ups are refused, and no reminders are sent.
21. Every trip sends one reminder 24 hours before it starts, with the subject "Reminder: Ridge Walk starts tomorrow at 09:00", and it goes only to people going, never to people waiting.
22. When a member signs up inside the last 24 hours, or the clock jumps past the reminder time, nobody gets a second or late-extra reminder: each going person gets at most one reminder per trip, sent at once if the trip has not yet started and the reminder is overdue, and a trip that is rescheduled before its reminder was sent gets the reminder at the new time.
23. When an organiser removes a member, that member is taken off every trip, their freed places go to the first waiting people with emails, their sessions and login links stop working immediately, and their name, email and phone are erased while an anonymous record of past attendance stays.
24. Organisers can create other organisers by setting "organiser": true, can demote or remove any organiser including themselves, and a request that would remove or demote the last organiser is refused with a 409.
25. An organiser can also sign up for trips as a member, and there are no roles beyond member and organiser.
26. Organisers cannot sign a member up or drop them out on their behalf, because members do that themselves.
27. When an organiser adds a member whose email matches an existing one in any capitalisation, such as Ann@Club.org and ann@club.org, the reply is a 409 saying "A member with this email already exists".
28. Members cannot view or edit their own profile in this version, and organisers correct details by removing and re-adding the member.
29. Organisers are not emailed about sign-ups or drop-outs, because the attendee list on the trip shows who is coming.
30. Trips and members accept extra fields such as "meeting_point" or "difficulty", and the server stores them and returns them unchanged.

## Round 1: how it is built

31. All trips, members, sign-ups, waiting orders, sessions, login tokens and sent-reminder marks are kept as JSON files under DATA_DIR, written to a temporary file and renamed so a crash never leaves half a file, and they are all still there after a restart.
32. The server handles one request at a time in a single process for one club of about 200 members, binds only to 127.0.0.1, and relies on a proxy in front for TLS and the https://club.example name.
33. Login tokens and sessions are long random strings, and the settings LOGIN_LINK_MINUTES=30, SESSION_DAYS=30, REMINDER_HOURS=24 and LOGIN_REQUESTS_PER_HOUR=5 can be changed through environment variables.
34. A background loop reads DATA_DIR/now.txt afresh every half second and sends due reminders, recording each one as sent before moving on, so a reminder is never sent twice and none is missed after a restart.
35. Each email is written to DATA_DIR/outbox/ as one JSON file with to, subject, body and kind, where kind is "login", "reminder", "confirmed", "waiting", "promoted", "changed" or "cancelled".
36. When an email cannot be written, the sign-up or change still succeeds, the email is kept in a queue file and retried every 10 seconds until it is written.
37. All email wording lives in code in one place, and every notification passes through a single send function so that new kinds or another channel such as SMS can be added later.
38. Organisers see only the current going and waiting lists, with no history or export, and the whole of DATA_DIR can be copied for backup and put back to restore.
39. The server appends one line per email, sign-up, drop-out and error to DATA_DIR/server.log, and trips, emails and the log are kept indefinitely except for the personal details of removed members.
40. Tests cover login and its limits, promotion on drop-out and on raised places, refused place reductions, reminders at 24 hours including clock jumps and restarts, cancellation, member removal, last-organiser protection, and duplicate emails.

## Round 2: the walkthrough

41. When a place opens on a trip that starts within 24 hours and members are waiting, every waiting member gets an email with the subject "A place opened on Ridge Walk: first to accept gets it", and the first one to call POST /trips/{id}/accept becomes going.
42. When a waiting member tries to accept a late place that someone else has already taken, they get a 409 saying "That place has already been taken" and keep their old position on the waiting list.
43. When nobody accepts a late place before the trip starts, the place stays empty and the offer simply ends with the trip.
44. When a member's membership expiry date has passed, they keep the places they already hold, can still log in, see trips and receive mail and reminders, but a new sign-up gets a 409 saying "Your membership expired on 2027-03-31".
45. When an organiser signs a member up or drops them out on their behalf, the same rules apply as for the member, so a full trip puts the member on the waiting list, and an expired membership or a started trip is refused with the same 409 messages.
46. When a member wants their name hidden from other going members, they send PATCH /me with {"show_name": false}, and the default is shown.
47. When a member's name is hidden, they still count in places taken and appear to other going members in the list as {"name": "A member"}.
48. When an organiser cuts a trip's places below the number going, nobody is promoted until the going count falls below the new places, and GET /trips/{id} shows the organiser "over_full": true.
49. When an organiser creates a trip with "repeat": {"every_weeks": 1, "count": 8}, the server creates 8 independent trips at once, and POST /trips/{id}/copy with a new starts_at copies the title, places, meeting_point and difficulty.
50. When an organiser adds many members, they send a raw CSV body with the header email,name,phone to POST /members/import (at most 500 rows), and the good rows are added while the reply lists each bad row, such as {"row": 4, "error": "A member with this email already exists"}.
51. When anyone asks for the trip list, they can narrow it with from=2027-05-01, to=2027-05-31, difficulty=moderate and include_past=true, where difficulty is one of easy, moderate or hard and matches exactly.

## Round 2: how it is built

52. Settings come from DATA_DIR/config.json, read once at startup, with defaults of timezone "Europe/London" (so 09:00 follows daylight saving), reminder_days 2, reminder_hour 9, late_window_hours 24 and guest_limit 0 (no guests in this version), and a malformed or invalid file such as reminder_hour 25 stops the server with a clear error.
53. MAIL_SENDER names a module whose send(message) raises on failure, a send that takes over 10 seconds counts as failed, and failed mail is retried every 10 seconds and listed in GET /mail/failures for organisers only.
54. Each trip mail of kind confirmed, promoted and changed carries an "ics" text field in the outbox JSON, cancelled mail carries an ics with METHOD:CANCEL, and reply_to lists the trip's "contacts" addresses set by the organiser, falling back to ORGANISER_EMAIL.
55. GET /export and IMPORT_FILE carry members, trips, sign-ups and config but no sessions or login tokens, and the server refuses to start with IMPORT_FILE when DATA_DIR already holds data.

## Round 3: the walkthrough

56. This server serves one club only, so a second club would run its own server with its own DATA_DIR and its own config.json.
57. When a member has a language preference in a later version, the club secretary can add a translated copy of a mail template beside the English one, and this version sends all mail in English.
58. When a trip leader or a treasurer is wanted later, this version still has only two roles, member and organiser, and every organiser can do everything.
59. When the club wants to record cost, kit list or payment status on a trip, the organiser sends them as extra fields on the trip, and the server stores them and returns them unchanged.

## Round 3: how it is built

60. When the club wants real mail or real texts, the secretary names a sender module in MAIL_SENDER, and that module reads its own SMTP or SMS credentials from environment variables, so no password is ever written into config.json or into the export.
61. Trips, sign-ups, the organiser log and the mail log are kept forever and nothing is archived or deleted automatically, because 200 members and a few dozen trips a year stay small enough for one process reading JSON files.
62. The export file and every data file carry "version": 1, and a newer server reads a version 1 file and upgrades it, and refuses with a clear error to read a file whose version is higher than it knows.
63. A README beside server.py gives the secretary the steps to start the server, to take a backup with GET /export, and to restore with IMPORT_FILE, and this version has no API keys and no webhooks, so another system connects only by logging in as a member or organiser.

## Round 4: the walkthrough

64. When a member asks for a login link, the address is compared ignoring capital letters and spaces, so "  Ann@Club.org " finds the member registered as ann@club.org.
65. When a login request has no valid email address in it, such as "ann@", the reply is a 400 saying "Please enter a valid email address" and nothing is counted against the 3 an hour.
66. When a member opens a login link that does not exist, the reply is a 401 saying "This login link is not valid".
67. When a member opens a login link that is more than 7 days old, the reply is a 401 saying "This login link has expired, please ask for a new one".
68. When a member whose account has been switched off opens a login link they were sent earlier, the reply is the same 401 "This login link is not valid".
69. When a member logs out with POST /logout, that session stops working at once and the reply is 200, while the member's other sessions on other devices keep working.
70. When a call arrives with no session, a wrong session or an ended session, the reply is a 401 saying "Please log in again".
71. When a member tries something only organisers may do, such as creating a trip, the reply is a 403 saying "Only organisers can do this".
72. When a committee member tries to change anything, the reply is a 403 saying "Committee members can look but not change".
73. A committee member is created by an organiser sending "committee": true instead of "organiser": true, and sees the same trip pages and going lists as an organiser.
74. When an organiser asks for GET /members, each member is listed with name, email, phone, membership_expires and last_login_at, and last_login_at is null for a member who has never logged in.
75. When a member has no expiry date, the membership never expires, and an organiser sets one as "membership_expires": "2027-03-31", which is still valid on that day and expired the day after.
76. When an organiser edits a member with PATCH /members/{id}, name, email, phone, membership_expires, organiser and committee can be changed, and a new email that another member already has gets the same 409 "A member with this email already exists".
77. When an organiser adds a member whose email belongs to a removed member, the reply is a 409 saying "This email belongs to a removed member, restore them instead".
78. When an organiser restores a removed member with POST /members/{id}/restore, the member can log in again but is not put back on any trip.
79. When a new member is welcomed, the email has the subject "Welcome to Hillside Walking Club" and says in one line how to sign up for a trip after following the link.
80. When a CSV file for POST /members/import has a first line other than "email,name,phone", or more than 500 rows, nothing is added and the reply is a 400 saying "The first line must be email,name,phone" or "At most 500 rows".
81. When the same email appears twice in one CSV file, the first row is added and the second is reported as {"row": 7, "error": "A member with this email already exists"}.
82. When an organiser creates a trip, "meeting_point" is required and a request without it gets a 400 saying "A trip needs a meeting point".
83. When a trip is created or changed with a difficulty other than easy, moderate or hard, the reply is a 400 saying "difficulty must be easy, moderate or hard".
84. When places is not a whole number such as "twelve" or 2.5, the reply is a 400 saying "places must be a whole number of 1 or more".
85. When someone asks for a trip that does not exist, the reply is a 404 saying "No such trip".
86. The trip list is soonest first even with include_past=true, and from and to are whole days in club time, so to=2027-05-31 includes a trip starting at 23:00 on the 31st.
87. When from or to is not a date such as 2027-05-31, the list is refused with a 400 saying "from and to must be dates like 2027-05-31".
88. Each trip a member fetches carries "my_status", which is {"status": "going"}, {"status": "waiting", "position": 2} or null when the member is not on the trip.
89. When a member signs up with {"guest": "Tom Baker"}, the guest takes a place of their own, counts in places_taken, and goes on the waiting list behind the member if only one place is free.
90. When a member tries to bring a second guest on one trip, the reply is a 409 saying "You can bring 1 guest on a trip".
91. Other going members see a guest as {"name": "Tom B. (guest of Mary O.)"}, and organisers see the guest's full name and the member's phone number.
92. A member takes their guest off with DELETE /trips/{id}/guest, the reply is 200, and the freed place is passed on at once as for any drop-out.
93. When a member drops out of a trip, their guest is taken off the trip too and the drop-out email says so.
94. When a member drops out, the email has the subject "You've dropped out of Ridge Walk", and a waiting member who leaves the list gets "You're off the waiting list for Ridge Walk".
95. When a member signs up for a full trip that has people waiting, or an over-full trip, the member joins the end of the waiting list and is never put ahead of anyone.
96. When a place is open inside the last 24 hours and a member who is not yet on the trip signs up, that member takes the place at once as if accepting the offer, and the others are told it has gone.
97. When an organiser raises a trip's places inside the last 24 hours, the new places are offered to everyone waiting, first to accept, instead of being given in order.
98. When someone calls POST /trips/{id}/accept and no place is on offer, the reply is a 409 saying "No place is on offer for this trip".
99. When someone who is not on the waiting list calls accept, the reply is a 409 saying "You are not on the waiting list for this trip".
100. When a place that was offered is taken, everyone else who was offered it gets an email with the subject "The place on Ridge Walk has gone", and they stay on the waiting list.
101. The text message for a late offer reads "Ridge Walk, Sat 1 May 09:30: a place is free. First to accept gets it." and is not sent to a member with no phone number, who still gets the email.
102. When a place is still empty 6 hours before the start, the trip's contacts get one email with the subject "Ridge Walk still has 1 empty place", and this is sent only for a trip that was full at some point.
103. When an organiser changes only a trip's places, nobody gets a "has changed" email apart from anyone who is promoted, and a changed meeting point does send the "has changed" email.
104. When an organiser changes a trip that is cancelled or has started, the reply is a 409 saying "This trip is cancelled" or "This trip has already started".
105. When an organiser cancels a trip, the optional reason is at most 500 characters, and a reason that is longer gets a 400 saying "The reason can be at most 500 characters".
106. When an organiser cancels a trip that is already cancelled, the reply is a 200 and no second email is sent.
107. The cancellation email body reads "Ridge Walk on Saturday 1 May 2027 at 09:30 is cancelled." followed by "Reason: " and the reason when one was given.
108. Every date and time in an email is written in club time in the form "Saturday 1 May 2027 at 09:30".
109. The reminder has the subject "Reminder: Ridge Walk is on Saturday 1 May at 09:30" and its body gives the meeting point, the start time and the line "Can't come? Reply to this email or drop out in the app so someone else can have your place."
110. A member sets how many days ahead the reminder comes with PATCH /me {"reminder_days": 3}, turns reminders off with {"reminders": false}, and a value outside 1 to 14 gets a 400 saying "reminder_days must be 1 to 14".
111. When a trip starts less than 2 days after it was created, each going member's reminder is sent at once, because the reminder time has already passed.
112. Each email is listed for organisers with GET /members/{id}/mail showing "delivered": true once the sender accepted it, and "opened": null because plain-text mail carries nothing that can say whether it was read.
113. When an organiser signs a member up, the member's email has the subject "Ann Lee has signed you up for Ridge Walk" and a drop-out has "Ann Lee has dropped you from Ridge Walk", naming the organiser.
114. When an organiser acts for a member who does not exist or has been removed, the reply is a 404 saying "No such member".
115. When a member sends a member_id other than their own, the reply is a 403 saying "Only organisers can act for another member".
116. When a member is removed, their places on trips that have not started are freed and passed on, and their places on trips that have already started stay in the lists.
117. When an organiser removes themselves, the reply is a 200 and their session ends at once.
118. The trip's contacts are a list of email addresses set with "contacts": ["jo@hillsidewalkers.example"], and an entry that is not an email address gets a 400 saying "contacts must be email addresses".
119. GET /trips/{id}/going.csv is for organisers and committee, has the header "name,phone,guest_of", lists going people in sign-up order, and gives a guest's own name with the member's name in guest_of.
120. GET /log entries look like {"at": "2027-04-20T10:15:00Z", "by": 3, "action": "signup", "member_id": 12, "trip_id": 5}, newest first, filtered with member=12, from=2027-04-01 and to=2027-04-30.
121. When a request body is not valid JSON, the reply is a 400 saying "The request body is not valid JSON".
122. The "kind" of each email is one of login, welcome, confirmed, waiting, promoted, dropped, offer, gone, changed, cancelled, reminder, alert or onbehalf.
123. The export holds a member's name and phone only for people still in the club's records, and removed members keep their name and email in it, switched off, so that nobody is lost when the club leaves.

## Round 5: how it is built

124. The club's values live in DATA_DIR/config.json, which is read once at startup, and any key left out takes its default.
125. The config keys and defaults are club_name "Hillside Walking Club", club_contact "secretary@hillsidewalkers.example", timezone "Europe/London", login_link_days 7, session_days 90, login_requests_per_hour 3, reminder_days 2, reminder_hour 9, late_window_hours 24, guest_limit 1, empty_place_alert_hours 6, claim_hours 24 and log_keep_days 730.
126. The day and hour settings must be whole numbers, reminder_hour is 0 to 23, timezone must be a real zone name, and any other value stops the server with one plain line and a non-zero exit.
127. The claim_hours setting is stored and checked as a whole number of 1 or more, but no rule uses it in this version because an offer stays open until the trip starts.
128. The only environment variables are PORT, DATA_DIR, ORGANISER_EMAIL, MAIL_SENDER and IMPORT_FILE, and MAIL_SENDER defaults to the bundled module mail_outbox, which writes the outbox files.
129. A MAIL_SENDER module's send(message) receives a dict with to, subject, body, kind, reply_to, ics and trip_id, and a message that is a text uses to as the phone number and has no subject.
130. A text message for a late offer is written as one JSON file in DATA_DIR/sms/ with to (the phone number), body and kind "offer", and a message with a delivery failure goes into the same retry queue as mail.
131. Every outbox file is named like 000123-promoted.json and also carries reply_to (a list of addresses), ics (text, or null when the mail has no calendar file), trip_id (or null) and created_at.
132. A refused call returns its 4xx status and the JSON body {"error": "trip_not_found", "message": "That trip could not be found."}, where error is a short snake_case code and message is a full plain sentence ending in a full stop with no field names.
133. Every earlier refusal wording is rewritten in that style, for example "That place has already gone." for a late or unwanted accept and "That member could not be found." for an unknown member.
134. POST /login/request always replies 200 {"ok": true}, whether or not the address belongs to a member and whether or not the limit has been reached.
135. POST /login replies 200 {"session", "member_id", "organiser", "committee"}, where committee is true or false, and it records last_login_at on the member.
136. POST /logout can be called by anyone logged in and replies 200 {"ok": true}.
137. GET /me can be called by anyone logged in and returns {"id", "name", "email", "phone", "membership_expires", "show_name", "reminders", "reminder_days", "offer_cutoff_days", "organiser", "committee"}.
138. PATCH /me can be called by anyone logged in and accepts show_name, reminders, reminder_days (1 to 14) and offer_cutoff_days (a whole number from 0 to 30, default 0, meaning no offer is made when the trip starts in fewer days than that), and it replies 200 with the same body as GET /me.
139. A member with a place on a trip asks for it with POST /trips/{id}/signup and may add "guest_name" and "guest_email", and a guest_email makes the guest receive that trip's reminder too.
140. A trip returned to a member has id, title, starts_at, places, places_taken, meeting_point, difficulty, cancelled, me and, for a member with a place, going, and a trip returned to an organiser or committee member also has contacts, cancel_reason, over_full and the full going and waiting lists.
141. Each going or waiting entry that an organiser sees is {"member_id", "name", "phone", "guest_name", "guest_email"}, where the two guest fields are null when there is no guest.
142. POST /trips/{id}/signup and POST /trips/{id}/dropout take an optional member_id for an organiser acting on a member's behalf, and POST /trips/{id}/dropout replies 200 {"status": "none"}.
143. POST /trips/{id}/accept can be called by a member and replies 200 {"status": "going"}, and DELETE /trips/{id}/guest replies 200 {"status": "going"}.
144. POST /trips/{id}/cancel takes an optional {"reason"}, and POST /trips with "repeat" replies 201 {"id": <first trip>, "ids": [all the new trip ids]}.
145. POST /trips/{id}/copy can be called by an organiser, takes {"starts_at"}, and replies 201 {"id"}.
146. GET /members, PATCH /members/{id}, POST /members/{id}/restore, GET /members/{id}/mail, GET /mail/failures, GET /export, GET /log and POST /members/import can be called only by an organiser, and GET /trips/{id}/going.csv by an organiser or a committee member.
147. GET /members replies {"members": [...]} with each member as {"id", "name", "email", "phone", "membership_expires", "last_login_at", "organiser", "committee", "removed"}, and PATCH /members/{id} and POST /members/{id}/restore reply 200 with that same single member.
148. GET /members/{id}/mail replies {"mail": [{"at", "kind", "subject", "delivered", "opened"}]} newest first.
149. GET /mail/failures replies {"failures": [{"id", "to", "subject", "kind", "failed_at", "attempts", "error"}]}.
150. GET /log replies {"log": [...]} newest first, and the log's own entries older than log_keep_days are dropped at startup and once a day.
151. POST /members/import replies 200 {"added": 12, "errors": [{"row": 4, "error": "A member with this email already exists."}]}.
152. A trip's contacts are set with PATCH /trips/{id} as {"contacts": [3, 7]} and a refused id gets 400 "Every contact must be an organiser."
153. Everything is kept as JSON files in DATA_DIR named members.json, trips.json, signups.json, sessions.json, login_tokens.json, login_requests.json, reminders_sent.json, mail_log.json, mail_queue.json and organiser_log.json, each holding "version": 1 and written to a temporary file and renamed.
154. Each sign-up record holds member_id, trip_id, status, guest_name, guest_email, a sequence number that fixes the waiting order, and the time it was made.
155. Sessions and login tokens are 32 random bytes in URL-safe text from secrets, and a switched-off member's tokens and sessions are kept but refused.
156. GET /export replies 200 with one JSON file {"version": 1, "config", "members", "trips", "signups", "organiser_log", "mail_log", "failed_mail"} that holds removed members and the waiting order, and holds no sessions or login tokens.
157. IMPORT_FILE is the path of an export file, and the server refuses to start with it when DATA_DIR already holds data or when the file's version is higher than 1, printing one plain line and exiting non-zero.
158. Email wording lives in templates/<kind>.txt beside server.py, with the first line as the subject and the rest as the body, and placeholders like {club_name}, {trip_title}, {when} and {reason}.
159. All times in replies and files are UTC like 2027-05-01T08:00:00Z, and all times in mail and in from and to filters use the club's timezone through zoneinfo.
160. The tests are Python unittest files in tests/ that start the real server on a free port with a fresh DATA_DIR and move the clock through now.txt.
161. They cover login links and the 3-an-hour limit, logout, promotion and the late-window offers, over-full trips, reminders at 09:00 club time including clock jumps and restarts, guests, cancellation with reason, member removal and restore, last-organiser protection, duplicate emails, the committee role, CSV import, export and import, and the shape of every refusal.
