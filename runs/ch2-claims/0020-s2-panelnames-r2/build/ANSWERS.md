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

**1.** Mileage: you listed `mileage_rate` among the settings but haven't said what it does, so the service will only store it (starting at £0.45 a mile) for treasurers to view and change, and will not work out any travel claim from it.

**Client:** No, mileage is a real kind of claim. A member sends whole miles in `miles` instead of an amount, and the amount is worked out at `mileage_rate`, 45p a mile, with no receipt needed. A claim with both miles and an amount is refused, and so are part miles.

**2.** When a treasurer wants to mark their own approved claim as paid, the service will refuse and another treasurer must do it.

**Client:** Fine.

**3.** When a treasurer wants to turn down their own claim, the service will refuse; they can withdraw it while it is still waiting.

**Client:** Fine.

**4.** When a claim has been marked paid with the wrong bank reference or payment date, nobody will be able to correct it.

**Client:** Fine.

**5.** When a member spots a mistake in a claim that is still waiting, they cannot edit it and must withdraw it and send a new one.

**Client:** Fine.

**6.** When a claim has been turned down, a treasurer cannot reverse that decision; the member has to send the claim again.

**Client:** Fine.

**7.** When a treasurer's own claim over £100.00 has only one other treasurer to approve it, it will wait until a second one is appointed.

**Client:** Fine.

**8.** When a treasurer gives a first approval and then stops being a treasurer, that approval will still count.

**Client:** Fine.

**9.** When a claim with only its first approval is turned down and sent again, it will need all its approvals afresh.

**Client:** Fine.

**10.** When one treasurer changes a money limit or claim rule, it will take effect without a second treasurer agreeing.

**Client:** Fine.

**11.** When any setting is changed, every treasurer will be emailed who changed it, the old value and the new one.

**Client:** Fine.

**12.** Anyone who can see a claim, including the member who sent it, will see its full history, with treasurers' names, reasons and bank reference.

**Client:** Fine.

**13.** When the independent examiner tries to send in a claim of their own, the service will refuse it.

**Client:** Fine.

**14.** A treasurer will be able to make a member a treasurer, or take that role away, without anyone else agreeing, except from the last treasurer.

**Client:** Fine.

**15.** The first treasurer, named at setup, can be removed like any other while another treasurer remains, and restarting the service will not bring them back.

**Client:** Fine.

**16.** When someone is made a treasurer, stops being one, or a treasurer is removed, all treasurers and the person affected will be emailed.

**Client:** Fine.

**17.** When a name or email address is wrong or changes, a treasurer will be able to correct it through the service.

**Client:** Fine.

**18.** When two people want to use the same email address, the service will refuse the second, ignoring capital letters.

**Client:** Fine.

**19.** When a removed person is added again with the same email address, they will return as the same person and see their old claims.

**Client:** Fine.

**20.** The daily list of waiting claims will include a treasurer's own claims and ones they have already approved, but not approved claims awaiting payment.

**Client:** Fine.

**21.** A claim will count as a duplicate when the same member's amount, spending date and description match, ignoring capitals and extra spaces, even if it has already been paid.

**Client:** Fine.

**22.** When a turned-down claim is sent again, the member may change any of its details, and anything they leave out stays as it was.

**Client:** Fine.

**23.** When a turned-down claim is sent again, there will be no deadline, but a changed spending date must be within the allowed days of the first sending.

**Client:** Fine.

**24.** When a turned-down claim is sent again, today's receipt rule, largest amount, category list and duplicate check will apply.

**Client:** Fine.

**25.** When a limit is changed, claims already sent in will not be rechecked, apart from the second-approval rule you described.

**Client:** Fine.

**26.** When the second-approval limit is raised after a first approval, the claim will not become approved by itself; another treasurer must still approve it.

**Client:** Fine.

**27.** When a category is renamed or dropped, claims already sent in will keep the old name, both on screen and in the spreadsheet file.

**Client:** Fine.

**28.** The category `other` will always be accepted, even if someone deletes it from the category file.

**Client:** Fine.

**29.** A change to the category file will only take effect after whoever hosts the service restarts it.

**Client:** Fine.

**30.** The spreadsheet file will hold all years together, with no choice of financial year.

**Client:** Fine.

**31.** In the spreadsheet file, "oldest first" will mean by the date the money was spent.

**Client:** No. Oldest first means by when the claim was sent in, not when the money was spent. Claims are paid in the order they came in.

**32.** In the spreadsheet file, any text a spreadsheet might run as a formula will get an apostrophe in front.

**Client:** Fine.

**33.** When a treasurer marks a claim paid with a payment date in the future or before the money was spent, it will be refused.

**Client:** Fine.

**34.** When one bank transfer covers several claims, the same reference may be used on each of them.

**Client:** Fine.

**35.** When only part of a claim has been paid, the service has no way to record it, and it stores no members' bank details.

**Client:** Fine.

**36.** When a claim is not yet approved, it cannot be marked as paid.

**Client:** Fine.

**37.** A claim with an amount of zero or less, more than two decimal places, or no description will be refused.

**Client:** Fine.

**38.** The 60 days will be counted by UK calendar date, so a claim sent on the 60th day after spending is accepted and on the 61st is refused.

**Client:** Fine.

**39.** When a member asks to see someone else's claim, the service will say there is no such claim.

**Client:** Fine.

**40.** Only treasurers will be able to get a list of members' names and email addresses.

**Client:** Fine.

**41.** The examiner will be able to see the settings, will get no emails except login links, and will be logged out after 8 hours like a treasurer.

**Client:** Fine.

**42.** When a treasurer tries to add someone as both treasurer and examiner, it will be refused.

**Client:** Fine.

**43.** When someone's role changes, they will be logged out and need a new login link.

**Client:** Fine.

**44.** When someone asks for more than 5 login links in an hour, further requests will be refused for a while.

**Client:** Fine.

**45.** When a removed person had a claim turned down, it will stay turned down, since they can no longer send it again.

**Client:** Fine.

**46.** When an approved claim is turned down, rejected and sent again, then approved and left unpaid, treasurers will not get a second overdue email.

**Client:** Fine.

**47.** The 10 days before an overdue email and the 18:00 time of the daily list will be fixed and not changeable by treasurers.

**Client:** Fine.

**48.** When the service was switched off at the time a daily list or overdue email was due, it will send it as soon as it starts again.

**Client:** Fine.

**49.** When the web host's mail service fails, the claim action will still go through and the service will keep trying to send the email.

**Client:** Fine.

**50.** The email saying a claim was turned down will include the reason, and the one saying it was paid will include the amount, date and bank reference.

**Client:** Fine.

**51.** When a claim is sent in, withdrawn or sent again, the member will get no email about it.

**Client:** Fine.

**52.** When you want different email wording, a developer will have to change it.

**Client:** Fine.

**53.** When the service first starts, it will not load any existing members or past claims, so earlier payments won't appear in the spreadsheet file or duplicate check.

**Client:** Fine.

**54.** Claims, names and email addresses, including those of former members, will be kept indefinitely with no automatic deletion.

**Client:** Fine.

**55.** When nobody acts on a claim, it will never expire or close by itself.

**Client:** Fine.

**56.** When a treasurer approves a claim from a partner or someone in their household, the service will not detect or block it.

**Client:** Fine.

**57.** When a member can't use the service, a treasurer will not be able to send in a claim on their behalf.

**Client:** Fine.

**58.** The service will handle one garden group and pounds only.

**Client:** Fine.

# The names a developer sent the client, and what the client said

**1.** Setting: environment variable `SITE_URL` sets the website address in login links (`<SITE_URL>/login?token=<token>`). It takes an http or https URL with any trailing slash ignored, and defaults to `https://garden.example`.

**Client:** Fine.

**2.** Setting: the five treasurer-editable settings are saved in the database file `DATA_DIR/garden.db`. Their starting values are `receipt_from` "10.00", `second_approval_over` "100.00", `largest_claim` "500.00", `mileage_rate` "0.45" (pounds per mile) and `claim_window_days` 60.

**Client:** Fine.

**3.** Setting values: the three money limits and `mileage_rate` are strings in pounds with two decimals, zero or more (`mileage_rate` and `largest_claim` must be above zero). `claim_window_days` is a whole JSON number, 1 or more.

**Client:** Fine.

**4.** Setting: environment variable `MAIL_COMMAND` is split into a program and arguments without a shell, and has no default (when unset, mail goes to the outbox). An exit code of 0 means the mail was sent.

**Client:** Fine.

**5.** New endpoint: `GET /members`, for treasurers only, lists current and removed members.

**Client:** Fine.

**6.** New endpoint: `PATCH /members/{id}`, for treasurers only, takes any of `name`, `email`, `treasurer` and `examiner`, and replies 200 with the updated member.

**Client:** Fine.

**7.** `GET /members` replies `{"members": [{"id": 1, "email": "...", "name": "...", "treasurer": false, "examiner": false, "removed": false}]}`.

**Client:** Fine.

**8.** The first treasurer, created from `TREASURER_EMAIL`, starts with `name` set to that email address until a treasurer corrects it.

**Client:** Fine.

**9.** Member ids and claim ids are whole JSON numbers counting up from 1. `POST /members` for a removed person's email replies 201 with their old `id`.

**Client:** Not for claims. A claim's `id` is a string of the year and a count, like `2027-001`, and the count starts again each calendar year without a number ever being used twice. It matches the numbers on the paper forms in the treasurer's folder.

**10.** `POST /login` replies with the contract's fields plus `"examiner": true or false`.

**Client:** Fine.

**11.** `GET /health` replies `{"status": "ok"}`.

**Client:** Fine.

**12.** `POST /login/request`, `POST /logout` and `DELETE /members/{id}` reply 200 with `{}`.

**Client:** Fine.

**13.** `approve`, `reject`, `paid`, `withdraw` and `resubmit` each reply 200 with the whole updated claim.

**Client:** Fine.

**14.** Every claim has these fields in addition to the contract's: `member_name`, `category`, `miles`, `receipt`, `submitted_at`, `rejection_reason`, `paid_on`, `reference`, `approvals` and `history`. Fields that don't apply are `null`, and empty lists are `[]`.

**Client:** Fine.

**15.** A claim's `miles` is a whole JSON number of 1 or more, or `null` for an ordinary claim. A mileage claim's `amount` is filled in as miles times `mileage_rate`.

**Client:** Fine.

**16.** A claim's `submitted_at` is the time it was first sent in, and resubmitting does not change it.

**Client:** Fine.

**17.** A claim's `approvals` lists the approvals that currently count, as `[{"member_id": 2, "name": "...", "at": "2027-01-10T12:00:00Z"}]`. It is emptied when the claim is rejected.

**Client:** Fine.

**18.** Each `history` entry is `{"at": "...", "member_id": 2, "name": "...", "action": "...", "details": {}}`, oldest first.

**Client:** Call the fields `at`, `by` and `what`: `at` an ISO 8601 time, `by` the member id, and `what` the step. The examiner asks who did what and when every year.

**19.** History `action` is one of `submitted`, `approved` (one entry per approval), `rejected`, `withdrawn`, `resubmitted` or `paid`.

**Client:** Not quite. On a claim that needs two approvals, the first is recorded as `first approval`, and `approved` is the step that makes it approved. The rest of the list is right: `submitted`, `rejected`, `paid`, `withdrawn`, `resubmitted`.

**20.** History `details` holds `reason` for `rejected`, `reference` and `paid_on` for `paid`, the changed fields as `{"field": {"old": ..., "new": ...}}` for `resubmitted`, and `{}` otherwise.

**Client:** Fine.

**21.** `GET /claims` returns `{"claims": [...]}` with each claim in full, including `history`, oldest first by `submitted_at`.

**Client:** Fine.

**22.** `GET /settings` replies, and `PUT /settings` answers 200, with `{"receipt_from": "10.00", "second_approval_over": "100.00", "largest_claim": "500.00", "mileage_rate": "0.45", "claim_window_days": 60, "categories": ["seeds and plants", "tools"]}`, where `categories` is the full loaded list and is read-only.

**Client:** Fine.

**23.** `PUT /settings` takes any subset of the five settings and leaves the others unchanged. If any value is invalid, nothing is changed.

**Client:** Fine.

**24.** A refused request has the body `{"error": "<one plain English sentence>"}`, and a duplicate claim adds `"duplicate_of": <claim id>`.

**Client:** Call it `reason`, a plain sentence a member could be shown, and add `field` naming the input when one input is at fault, like `amount` or `token`. The screen has to put the message beside the right box.

**25.** Refusal codes: 400 for bad or missing input, 401 for no valid session or a bad login token, 403 for something your role or ownership forbids, 404 for something missing or hidden from you, 409 for a clash with the current state or an existing record, and 429 for too many login link requests.

**Client:** Fine.

**26.** In the CSV, `number` is the claim id, `member` is the person's current name, `amount` has two decimals with no £ sign, dates are `YYYY-MM-DD`, and `paid_on` and `reference` are empty until paid.

**Client:** Fine.

**27.** Mail `kind` for the notice that a setting was changed is `settings_changed`.

**Client:** Fine.

**28.** Mail `kind` for the notice that someone became a treasurer, stopped being one, or was removed while a treasurer is `role_changed`.

**Client:** Fine.
