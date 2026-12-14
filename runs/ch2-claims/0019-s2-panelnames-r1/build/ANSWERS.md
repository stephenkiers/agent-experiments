# Questions put to the client, and the client's answers

**Q1.** Can a treasurer approve, reject or mark as paid their own claim, or must a different treasurer do it (and if there is only one treasurer, what should happen to their claims)? Is this rule fixed or likely to change?

**A.** A treasurer cannot approve their own claim; another treasurer has to. The treasurer buys more than anyone, and it must not look as if they pay themselves. I haven't thought about reject, paid, the one-treasurer case or whether the rule will change. Your call.

**Q2.** Should ordinary members see only their own claims, with treasurers seeing all of them, or should everyone see everyone's claims (including descriptions, amounts, status and rejection reasons)?

**A.** A member sees only their own claims, and treasurers see all of them. What people spend, and what they get turned down for, is their own business.

**Q3.** Do members need to attach a receipt (photo or PDF), now or in a later version, and must one be there before a claim can be approved? If receipts are handled outside the service, how does the treasurer check them?

**A.** A claim of £10.00 or more must say where its receipt is, as a short text in a field called `receipt`, with the limit as the setting `receipt_from`. Under £10.00 no receipt is asked for, because nobody keeps the receipt for a ball of twine. The receipt is words, not a file: 'paper, in the green tin' or 'photo sent to the treasurer'. The service does not hold pictures.

**Q4.** How do members get paid (bank transfer, cash, cheque), should the service store bank details, and do you need to record a payment date, method or reference? Might payments later be made in batches, partially or through a bank export?

**A.** When marking a claim paid the treasurer must give the bank reference, and may give `paid_on`. Without a date it is today. Call it `POST /claims/{id}/paid` with `reference`. Without the reference nobody can match a claim to the bank statement. I haven't thought about bank details, batches or partial payments. Your call.

**Q5.** Can a treasurer undo a mistake, such as reversing an approval or rejection, or unmarking a claim wrongly marked as paid, and if so which changes are allowed?

**A.** An approved claim can still be rejected, with a reason, until it is paid. A paid claim is final, because once the money has left the service cannot get it back. Mistaken approvals happen. I haven't thought about reversing a rejection. Your call.

**Q6.** Is it right that only approved claims can be marked as paid, and that a paid claim can never be changed?

**A.** Yes, a paid claim is final. Once the money has left, the service cannot get it back, so it shouldn't pretend to. I haven't thought about the first part. Your call.

**Q7.** Can a member edit or withdraw their own claim while it is still waiting for a decision?

**A.** A member can withdraw their own claim while it is still `submitted`, with `POST /claims/{id}/withdraw`. It then shows as `withdrawn` and nothing more can happen to it. That saves the treasurer a rejection. I haven't thought about editing. Your call.

**Q8.** After a claim is rejected, is it final (the member sends a new one), or can the member correct and resubmit the same claim?

**A.** The member can correct a rejected claim and send it again with `POST /claims/{id}/resubmit`, and it keeps its number. Most rejections are a wrong amount or a missing receipt, and one number per purchase keeps the books readable.

**Q9.** Does any claim need a second approval, for example above a certain amount or by a committee, now or later? If so, what is the threshold and who can give it?

**A.** A claim over £100.00 needs two different treasurers to approve it, and £100.00 exactly needs one. It is the same rule as the bank mandate. After the first approval it stays `submitted`, and the member is told only after the second. The limit is the setting `second_approval_over`.

**Q10.** When a member is removed, what should happen to their submitted or approved-but-unpaid claims: can they still be approved and paid, are they cancelled, or should removal be blocked until they are settled?

**A.** Their claims stay. They can still be approved and paid, and the mails still go to that person's old address. They left the group, but the group still owes them the money.

**Q11.** When a member is removed, should they lose access immediately, including any current sessions and unused login links?

**A.** Yes, a removed member can't log in or send new claims any more.

**Q12.** Should a removed member's past claims stay on record with their name, and can they be added back later with the same email as the same person, seeing their old claims?

**A.** Yes, their claims stay, and their name still shows in the export. I haven't thought about adding them back. Your call.

**Q13.** Do you need to make existing members treasurers or remove that role (for instance at handover), may any treasurer do this alone, and should the person named in TREASURER_EMAIL ever be removable?

**A.** I haven't thought about that. Your call.

**Q14.** Can a treasurer remove another treasurer, themselves or the first treasurer, and should the service refuse to remove the last one? Is adding a second treasurer in advance enough cover if one is away, ill or steps down?

**A.** The last treasurer cannot be removed. With no treasurer nobody can approve or add one, and it would need the developer. With two, one can remove the other, but the one left then can't be removed.

**Q15.** Do you need a record of who approved, rejected or marked each claim as paid, and when, for your accounts or an audit, and who (including the member) may see it?

**A.** Yes. Each claim carries its `history`: every step, with when, who and what. The examiner asks this every year. I haven't thought about who may see it. Your call.

**Q16.** Is there a time limit for claiming after the money was spent (for example 90 days), should late claims be refused or just flagged, and might the limit change from year to year?

**A.** A claim must be sent within 60 days of the day the money was spent, and later ones are refused, as is a spend date in the future. Claims from last summer turn up after the year's accounts are closed. It's the setting `claim_window_days`, which a treasurer can change.

**Q17.** Is there a maximum amount for a single claim (including to catch typing mistakes), what should happen to a claim above it, and might the limit change over time?

**A.** £500.00 is the most for one claim, and anything bigger is refused. Bigger sums go to a committee vote first and are paid by invoice, not a claim. It's the setting `largest_claim`.

**Q18.** If a claim looks like a duplicate (same member, amount, date and description, such as from a double click), should it be blocked, flagged to the treasurer or accepted as normal?

**A.** Block it, with a 409 and `duplicate_of` naming the first claim. Paying twice is the mistake that is hard to undo. A claim that was rejected or withdrawn doesn't count.

**Q19.** Who should be emailed about which events (for example, should treasurers hear about new claims, one by one or as a periodic digest), and will members want to choose what they receive?

**A.** Treasurers get no mail when a claim comes in. Each treasurer gets one mail a day at 18:00 UK time, kind `digest`, listing the claims waiting, and none on a day with nothing waiting. Ask me about specifics.

**Q20.** Should anyone be reminded about claims left waiting (undecided, or approved but unpaid), and if so who, after how many days and how often?

**A.** When a claim has been approved for 10 days and is still not paid, each treasurer gets one mail of kind `overdue` naming it, once per claim. The member isn't sent it. Approving feels like finishing, and the transfer gets forgotten.

**Q21.** Do you need a list or export for your accounts (such as a CSV of claims by date range or status, or totals by category), and what is your financial year?

**A.** Yes, a CSV from `GET /export/claims.csv` with exactly the spreadsheet's columns: `number,member,category,spent_on,amount,status,paid_on,reference`. It's for treasurers and the examiner only. Our year runs 1 April to 31 March, as in the constitution.

**Q22.** Should claims be recorded against, or checked against, a category, budget, project or grant fund, now or in future, and if so which ones?

**A.** Each claim has a `category` from a list kept in a plain text file, `categories.txt`, which a treasurer can edit. A claim with none is `other`, and one not on the list is refused. The accounts are reported by category, and the committee adds one most years.

**Q23.** How long should an emailed login link stay usable (is 15 minutes and single use acceptable?), and might you want to change this later?

**A.** No, 30 minutes and once only. This is about money, and half an hour is enough to find the email. I haven't thought about changing it later. Your call.

**Q24.** How long should someone stay logged in before they need a new link (for example 7 or 30 days), and might you want to change this later?

**A.** A treasurer's session lasts 8 hours and a member's 30 days, and `POST /logout` ends one at once. A treasurer may use the shared laptop in the hall, and a member on their own phone shouldn't have to log in each time. I haven't thought about changing it later. Your call.

**Q25.** If someone requests a login link for an address that isn't a member, is it right to send nothing and reply exactly as for a member, so outsiders can't discover who belongs?

**A.** No. Tell them, with a 404 and a line saying to ask the treasurer, and send no mail. The membership list is pinned to the hall noticeboard, and a silent 'check your email' leaves people waiting for a mail that never comes.

**Q26.** Should repeated login link requests for one address be limited to stop inbox flooding, and if so what limit (for example 5 per hour)?

**A.** I haven't thought about that. Your call.

**Q27.** Should requesting a new login link cancel any earlier unused links for that person?

**A.** Yes, only the newest link works. People ask three times and then click the oldest mail.

**Q28.** May ordinary members see a list of other members' names or email addresses anywhere, or is the member list for treasurers only?

**A.** I haven't thought about that. Your call.

**Q29.** How long must claim records and members' names and emails be kept, and when must a former member's personal details be deleted?

**A.** I haven't thought about that. Your call.

**Q30.** If a member's or treasurer's name or email address is mistyped or changes, should a treasurer be able to correct it in the app, or is editing the setup by whoever hosts it acceptable?

**A.** I haven't thought about that. Your call.

**Q31.** Should the other treasurers or the affected person be emailed when someone is added as a treasurer or removed, so that misuse of treasurer powers gets noticed?

**A.** I haven't thought about that. Your call.

**Q32.** Do you already have a member list or outstanding claims that need loading in at the start, and roughly how many?

**A.** I haven't thought about that. Your call.

**Q33.** Do you expect to move from the outbox files to a real email service, or to change the website address used in login links, once this goes live?

**A.** Yes, we'll move to the web host's mail service next year. When `MAIL_COMMAND` is set, hand each mail to that command as JSON on its standard input and write nothing to the outbox. I haven't thought about the website address. Your call.

**Q34.** Do any claims expire or close automatically if nobody acts on them?

**A.** I haven't thought about that. Your call.

**Q35.** Will there likely be roles beyond member and treasurer, such as a chair, committee approver or read-only auditor?

**A.** Yes, the independent examiner, who can read every claim and change nothing. A member is added with `"examiner": true`. Today examining the accounts means printing everything.

**Q36.** Is there any chance you will need currencies other than pounds?

**A.** I haven't thought about that. Your call.

**Q37.** Might this service later be shared by other garden groups or separate sub-groups, each with their own treasurer and claims?

**A.** I haven't thought about that. Your call.

**Q38.** Will you need to change the wording of emails yourself without a developer, or is changing it in the code fine?

**A.** I haven't thought about that. Your call.

**Q39.** Are there existing claims, especially ones already paid or still owed, that must be loaded in at the start so the year's export is complete and nothing gets paid twice?

**A.** I haven't thought about that. Your call.

**Q40.** When a rejected claim is corrected and resubmitted, is the 60-day limit checked again as of the resubmission date (so a late rejection could make it impossible to resend), or is it enough that the first submission was in time? If the latter, is there a deadline for resubmitting?

**A.** It's enough that the first submission was in time. The 60 days aren't counted again when a rejected claim is sent back. I haven't thought about a deadline for resubmitting. Your call.

**Q41.** A treasurer's own claim over £100 needs two other treasurers to approve it. How many treasurers do you have, and if there aren't two others, is it right that the claim simply waits until one is appointed, or should something else happen?

**A.** Two or three of us, as a rule. Yes, both approvals on a treasurer's own claim over £100 must come from other treasurers. I haven't thought about what happens when there aren't two others. Your call.

**Q42.** Should the CSV export include claims of every status (including rejected and withdrawn) or only paid ones, and should it be limitable to one April–March financial year? If so, is a claim placed in a year by the date spent or the date paid?

**A.** Every claim, one row each, whatever its status, oldest first. I haven't thought about limiting it to one financial year or which date would place it. Your call.

**Q43.** Which settings should treasurers be able to change without a developer (`receipt_from`, `second_approval_over`, `largest_claim`, `claim_window_days`, the 10-day overdue period, the 18:00 digest time), and should changing the money limits or claim rules need a second treasurer to agree, given that one treasurer could raise a limit and then approve a large claim alone?

**A.** Treasurers can change `receipt_from`, `second_approval_over`, `claim_window_days`, `largest_claim` and `mileage_rate`, because the committee votes on these at the annual meeting. I haven't thought about the overdue period, the digest time, or a second treasurer agreeing to a change. Your call.

**Q44.** How should treasurers change the settings and the category list: through the service itself, so the screens can offer it, or by editing files on the computer that hosts it?

**A.** The settings go through the service, `GET /settings` and `PUT /settings`. The categories are a plain text file, `categories.txt` beside `server.py`, one per line, read when the server starts.

**Q45.** When a limit or the category list changes (including a category being renamed or dropped), should claims already sent in keep the rules, number of approvals and category name they were accepted under, both in the records and in the export?

**A.** The second-approval limit is checked when each approval is given, against the setting as it is then. I haven't thought about old claims keeping a renamed or dropped category. Your call.

**Q46.** In the daily digest, what counts as 'waiting' for each treasurer: only claims that treasurer can still approve (not their own or ones they've already approved) or every undecided claim, and should approved-but-unpaid claims be included?

**A.** Every claim still waiting for a decision goes on the list, including one over £100 that has only its first approval. I haven't thought about leaving out a treasurer's own claims or adding approved-but-unpaid ones. Your call.

**Q47.** Do any members share an email address (a couple or household, say), or can we require each person to have their own, since whoever reads that inbox can log in as them?

**A.** I haven't thought about that. Your call.

**Q48.** Can the independent examiner also send in claims of their own (for example as an ordinary member who buys things for the garden) or also be a treasurer, or must their account be strictly read-only to stay independent?

**A.** The examiner is not a treasurer, and in that role they read everything and change nothing. I haven't thought about them sending in claims of their own. Your call.

**Q49.** Will a treasurer ever need to send in a claim on behalf of a member who can't or won't use the service?

**A.** I haven't thought about that. Your call.

**Q50.** May a treasurer approve a claim from their partner or someone in their household, or should the service be told about such links and block it?

**A.** I haven't thought about that. Your call.

**Q51.** If a treasurer gives the first approval of a claim over £100 and is then removed (or stops being a treasurer) before the second, does that first approval still count?

**A.** I haven't thought about that. Your call.

**Q52.** What categories should the list start with (please give them as your spreadsheet spells them)?

**A.** Seeds and plants, tools, hall hire, refreshments, printing, travel, other. They go in `categories.txt`, one per line.

**Q53.** If a treasurer enters the wrong bank reference or `paid_on` date when marking a claim paid, should they be able to correct just those details, with the change recorded in the history?

**A.** I haven't thought about that. Your call.

# The plan a developer sent the client, and what the client said

**1.** Mileage: you listed `mileage_rate` among the settings but haven't said how mileage works, so the service will only store the rate (starting at £0.45 a mile) and let treasurers change it. It will not work out any claim from miles, and a travel claim is typed in as an amount in pounds.

**Client:** No, mileage is a claim of its own. A member sends `miles`, a whole number, in place of `amount`, and it is paid at `mileage_rate`, 45p a mile, with no receipt needed. A claim with both miles and an amount is refused.

**2.** When a claim is the treasurer's own, that treasurer cannot reject it or mark it as paid either; another treasurer has to do it.

**Client:** Fine.

**3.** When there aren't enough other treasurers to decide or pay a treasurer's claim (only one treasurer, or a claim over the two-approval limit with only one other), it simply waits until another treasurer is appointed.

**Client:** Fine.

**4.** When a treasurer has given the first of two approvals and then is removed or stops being a treasurer, that approval still counts.

**Client:** Fine.

**5.** When a claim has only its first approval, any treasurer other than the claimant can still reject it, including the one who approved it, and one rejection is enough.

**Client:** Fine.

**6.** When a rejected claim is sent in again, any earlier approvals are wiped and it needs approving afresh.

**Client:** Fine.

**7.** When a claim has been rejected, a treasurer cannot undo the rejection; the member corrects it and sends it again, with no deadline for doing so.

**Client:** Fine.

**8.** When a claim has not been approved, it cannot be marked as paid.

**Client:** Fine.

**9.** When a treasurer has typed the wrong bank reference or payment date, a treasurer other than the claimant can correct those two details on the paid claim. Both the old and new values stay in the history, and nothing else about the claim can change.

**Client:** Fine.

**10.** When a treasurer gives a payment date in the future, or earlier than the day the money was spent, it is refused.

**Client:** Fine.

**11.** When a member spots a mistake in a claim that is still waiting, they cannot edit it; they withdraw it and send a new one.

**Client:** Fine.

**12.** When a member sends a rejected claim again, they can change the amount, date, description, category or receipt note, and anything left out stays as it was. It is checked against the current limits, categories and duplicate rule.

**Client:** They can change `miles` as well when sending it again. Otherwise that's right.

**13.** When the spending date is changed on a claim being sent again, the new date must be within the claim window counted back from the day the claim was first sent.

**Client:** Fine.

**14.** When counting the days allowed for claiming, we use UK calendar dates, and a claim sent on the last day of the window (day 60 at present) is still accepted.

**Client:** Fine.

**15.** When we check for a double claim, the same member, amount, spending date and description count as the same even if capitals or spacing differ, whatever the category or receipt note says.

**Client:** Fine.

**16.** When a claim has a zero or negative amount, more than two decimal places, a pound sign or commas, or no description, it is refused with a sentence saying what to fix. A blank receipt note counts as no receipt note.

**Client:** Not the pound sign. A leading `£` is taken, as are spaces around the amount and one decimal place or none, so `£12.5` is kept as `12.50`. People type it that way.

**17.** When a category is renamed or dropped from the list, claims already sent keep the old name, both on screen and in the export.

**Client:** Fine.

**18.** When a claim's category differs from the list only in capitals it is accepted, and `other` is always accepted even if someone deletes it from the file.

**Client:** Fine.

**19.** When the category file is edited, the change takes effect only after whoever hosts the service restarts it.

**Client:** Fine.

**20.** When a treasurer changes a setting, one treasurer can do it alone with no second agreement. The other treasurers are emailed the old and new values, and the change is recorded with who made it and when.

**Client:** Fine.

**21.** When a limit changes, claims already sent are not refused because of it, and claims already approved stay approved.

**Client:** Fine.

**22.** When the two-approval limit is raised above a claim that has one approval, it does not become approved by itself; it waits for one more approval from a different treasurer.

**Client:** Fine.

**23.** The 10 days before an overdue reminder and the 18:00 digest time are fixed, and treasurers cannot change them.

**Client:** Fine.

**24.** When a role or detail needs changing, any one treasurer can make an existing member a treasurer or examiner, take that role away, or correct a name or email address. The only treasurer cannot be stripped of the role.

**Client:** Fine.

**25.** When someone is made a treasurer or examiner, loses that role, or a treasurer is removed, the person affected and all treasurers are emailed.

**Client:** Fine.

**26.** When someone's role or email address changes, they are logged out and have to ask for a new link.

**Client:** Fine.

**27.** When there is another treasurer, the first treasurer can be removed like anyone else, and restarting the service does not bring them back.

**Client:** Fine.

**28.** When a removed person is added again with the same email address, they come back as the same person with their old claims.

**Client:** Fine.

**29.** When someone is added with an email address a current member already has (capitals ignored), it is refused, so each person, including each half of a couple, needs their own address.

**Client:** Fine.

**30.** When a removed person asks for a login link, they get the same 'ask the treasurer' reply as a stranger, and any session or unused link they had stops working at once.

**Client:** Fine.

**31.** When a removed person has a rejected claim, nobody can send it again for them, and it stays rejected.

**Client:** Fine.

**32.** The examiner cannot send in claims at all, even for their own spending, and cannot also be a treasurer.

**Client:** Fine.

**33.** The examiner is logged out after 8 hours, like a treasurer.

**Client:** Fine.

**34.** When one address asks for more than 5 login links in an hour, further requests are refused with a message to try again later.

**Client:** Fine.

**35.** When members use the service, they cannot see the list of other members; only treasurers and the examiner can.

**Client:** Fine.

**36.** When anyone can see a claim, including the member who sent it, they also see its full history, with the names of the treasurers who acted and any rejection reasons.

**Client:** Fine.

**37.** When someone tries to open a claim they are not allowed to see, they are told it does not exist. When they try something their role or the claim's state does not allow, it is refused with a sentence saying why.

**Client:** Fine.

**38.** When a claim is approved, rejected or paid, the member's email gives the claim number, amount and description, plus the reason if rejected, or the bank reference and date if paid. Nothing is emailed when a claim is sent in, sent again or withdrawn.

**Client:** Fine.

**39.** When the daily digest goes out, each treasurer's copy lists their own waiting claims too, but not claims that are approved and still unpaid.

**Client:** Fine.

**40.** When the service is switched off at 18:00, that day's digest goes as soon as it is running again the same day; after midnight it is skipped.

**Client:** Fine.

**41.** When the web host's mail command fails, the approval or other action still goes through, and the service keeps the email and tries sending it again.

**Client:** Fine.

**42.** When nobody acts on a claim, it never expires or closes by itself.

**Client:** Fine.

**43.** The export includes all years unless a financial year is asked for, and then a claim belongs to the year in which the money was spent.

**Client:** Fine.

**44.** In the export, 'oldest first' means in the order claims were first sent in, the member column shows their current name, and unpaid claims have the payment date and reference left blank.

**Client:** Fine.

**45.** When text in the export could be read by a spreadsheet as a formula (for example a name starting with =), it is marked so that it shows as plain text.

**Client:** Fine.

**46.** Claim numbers count up from 1 and are never reused.

**Client:** No. A claim's number is the year and a count, like `2027-001`, and it is the claim's `id`, a string. The count starts again each calendar year, and a number is never used twice. It matches the paper forms in my folder.

**47.** When settings are viewed, anyone logged in can see the current limits, so the screens can show them, but only treasurers can change them.

**Client:** Fine.

**48.** The service stores no bank details and does not handle part payments, batches of payments or bank files.

**Client:** Fine.

**49.** A treasurer cannot send in a claim on behalf of someone else.

**Client:** Fine.

**50.** The service does not know who shares a household, so a treasurer is not stopped from approving a partner's claim.

**Client:** Fine.

**51.** Claims, names and email addresses are kept indefinitely, including those of former members; nothing is deleted automatically.

**Client:** Fine.

**52.** The service starts with only the first treasurer (shown by their email address until a name is entered). No old claims or member list are loaded, so members are added one at a time.

**Client:** Fine.

**53.** The service handles pounds only, for this one garden group only.

**Client:** Fine.

**54.** Changing the wording of emails, or the website address in login links, needs a developer.

**Client:** Fine.

# The names a developer sent the client, and what the client said

**1.** Storage: everything saved goes in one SQLite file, `DATA_DIR/garden.db`, including members, sessions, claims, settings and unsent mail; there is no separate settings file.

**Client:** Not quite. Each claim must also be kept as its own readable file, `DATA_DIR/claims/<id>.json`, holding the claim as the service shows it and updated on every change. The examiner, or the next treasurer, should be able to open one claim without the program.

**2.** Setting `receipt_from` is kept in `garden.db` and changed through `PUT /settings`; it is a string of pounds with two decimals, "0.00" or more, default "10.00".

**Client:** Fine.

**3.** Setting `second_approval_over` is kept in `garden.db`; it is a string of pounds with two decimals, "0.00" or more, default "100.00".

**Client:** Fine.

**4.** Setting `largest_claim` is kept in `garden.db`; it is a string of pounds with two decimals, greater than zero, default "500.00".

**Client:** Fine.

**5.** Setting `claim_window_days` is kept in `garden.db`; it is a whole JSON number, 0 or more, default 60.

**Client:** Fine.

**6.** Setting `mileage_rate` is kept in `garden.db`; it is a string of pounds per mile with two decimals, greater than zero, default "0.45".

**Client:** Fine.

**7.** Setting `MAIL_COMMAND` is an environment variable holding a command and its arguments, split like a shell line but run without a shell; unset or empty (the default) means mail goes to the outbox.

**Client:** Fine.

**8.** With `MAIL_COMMAND`, a non-zero exit or no finish within 30 seconds counts as failure, and that mail is retried every 60 seconds until it succeeds.

**Client:** Fine.

**9.** New endpoint `GET /members`, for treasurers and the examiner, replies `{"members": [{"id", "name", "email", "treasurer", "examiner", "removed"}]}`, including removed members, with `removed` true or false.

**Client:** Fine.

**10.** New endpoint `PATCH /members/{id}`, for treasurers, takes any of `{"name", "email", "treasurer", "examiner"}` and replies with that member in the same shape as in `GET /members`.

**Client:** Fine.

**11.** New endpoint `POST /claims/{id}/correct-payment`, for a treasurer other than the claimant, takes `{"reference", "paid_on"}` (either or both) and replies with the claim.

**Client:** Fine.

**12.** New endpoint `GET /categories`, for anyone logged in, replies `{"categories": ["seeds and plants", ...]}` with the list the server read at startup, plus `other`.

**Client:** Fine.

**13.** The export takes an optional query `?financial_year=2026`, meaning spending dates from 2026-04-01 to 2027-03-31; without it every year is included.

**Client:** Fine.

**14.** Member ids are whole numbers, and adding a removed email address again returns 201 with the old `id`.

**Client:** Fine.

**15.** The first treasurer's `name` is their email address until changed with `PATCH /members/{id}`.

**Client:** Fine.

**16.** The `POST /login` reply also carries `"examiner": true or false`.

**Client:** Fine.

**17.** Every claim also carries `member_name`, `category`, `receipt` (text or null) and `sent_at` (the time it was first sent).

**Client:** Fine.

**18.** Every claim also carries `miles` (a whole number or null) and `rate` (the pounds-per-mile string used, or null); for a mileage claim `amount` is worked out when it is sent or sent again.

**Client:** Fine.

**19.** Every claim also carries `rejection_reason`, `paid_on` and `reference`, each null when it does not apply.

**Client:** Fine.

**20.** Every claim also carries `approvals`, a list of `{"member_id", "name", "at"}` for the approvals that currently count.

**Client:** Fine.

**21.** Each `history` entry is `{"at", "member_id", "name", "action", "details"}`, oldest first, where `member_id` and `name` say who acted.

**Client:** No. Each `history` entry is `{"at", "by", "what"}`, with `at` an ISO 8601 time and `by` the member id of whoever acted. The examiner asks who did what and when, every year.

**22.** The history `action` is one of `sent`, `approved`, `rejected`, `withdrawn`, `resubmitted`, `paid` or `payment_corrected`.

**Client:** No. `what` is one of `submitted`, `first approval`, `approved`, `rejected`, `paid`, `withdrawn` or `resubmitted`. Say `submitted`, not `sent`, and record the first of two approvals as `first approval`.

**23.** History `details` is an object, empty if there is nothing to add: `reason` for a rejection, `reference` and `paid_on` for payment, and `changes` as `{"field": {"old", "new"}}` for a resubmission or payment correction.

**Client:** Fine.

**24.** `GET /settings` replies with the five settings as top-level fields under their own names, plus `history`, a list of `{"at", "member_id", "name", "changes": {"setting_name": {"old", "new"}}}`; the history is shown only to treasurers and the examiner.

**Client:** Fine.

**25.** `PUT /settings` takes any subset of the five settings, leaves the others unchanged, and replies with the same body as `GET /settings`.

**Client:** Fine.

**26.** The approve, reject, paid, withdraw and resubmit calls each reply 200 with the whole claim.

**Client:** Fine.

**27.** `GET /health` replies `{"status": "ok"}`, and `POST /login/request`, `POST /logout` and `DELETE /members/{id}` reply `{}`.

**Client:** Fine.

**28.** A refused request has the body `{"error": "a sentence saying what to fix"}`, and the duplicate refusal adds `duplicate_of` to it.

**Client:** No. A refusal carries `reason`, a plain sentence a member could be shown, and `field` naming the input at fault when there is one, such as `amount` or `token`. The screen has to put the message beside the right box.

**29.** Refusals use 400 for bad input, 401 for no valid session or login token, 403 for a role that is not allowed, 404 for something missing or hidden, 409 for a claim or member state that forbids the action, and 429 for too many login links.

**Client:** Fine.

**30.** Mail telling people of a role change or a treasurer's removal has kind `role`.

**Client:** Fine.

**31.** Mail telling the other treasurers of a changed setting has kind `settings`.

**Client:** Fine.
