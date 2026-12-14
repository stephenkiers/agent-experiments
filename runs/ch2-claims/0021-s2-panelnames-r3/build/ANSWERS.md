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

**1.** Mileage: `mileage_rate` will be a setting treasurers can see and change, starting at £0.45 a mile, but the service will not calculate anything from it, so a member claiming travel types in the amount in pounds.

**Client:** No. A claim can carry `miles`, a whole number, in place of an amount, and the service works it out at the `mileage_rate`, 45p a mile. A claim with both miles and an amount is refused, and mileage never needs a receipt.

**2.** Your own claim, marking paid: a treasurer cannot mark their own claim as paid, so another treasurer has to do that.

**Client:** Fine.

**3.** Your own claim, turning down: a treasurer cannot reject their own claim, though they can withdraw it while it is still waiting.

**Client:** Fine.

**4.** Only one treasurer: that treasurer's own claims wait until a second treasurer is appointed.

**Client:** Fine.

**5.** Too few other treasurers: a treasurer's own claim over £100.00 waits until there are two other treasurers to approve it.

**Client:** Fine.

**6.** Paying too early: only an approved claim can be marked as paid, so one still waiting, including one with only its first approval, is refused.

**Client:** Fine.

**7.** Wrong payment details: once a claim is marked paid, a mistyped bank reference or payment date cannot be corrected.

**Client:** Fine.

**8.** Undoing a rejection: a treasurer cannot reverse it, so the member has to send the claim back.

**Client:** Fine.

**9.** Changing a waiting claim: a member cannot edit it, and has to withdraw it and send a new one.

**Client:** Fine.

**10.** Changing treasurers: any one treasurer can make a member a treasurer, or return a treasurer to being an ordinary member, except that there must always be at least one treasurer.

**Client:** Fine.

**11.** Removing treasurers: any treasurer can remove another, themselves or the first treasurer, as long as one treasurer remains.

**Client:** Fine.

**12.** Change of role: when someone becomes or stops being a treasurer, they are logged out and need a new link.

**Client:** Fine.

**13.** Watching treasurer powers: every treasurer, including the person affected, gets an email when someone is made a treasurer, stops being one or is removed as one.

**Client:** Fine.

**14.** Changing settings: one treasurer can change a setting without a second agreeing, and every treasurer gets an email showing the old and new values.

**Client:** Fine.

**15.** Fixed timings: the 10 days before an overdue notice and the 18:00 digest time cannot be changed by treasurers.

**Client:** Fine.

**16.** Removed approver: a first approval still counts if the treasurer who gave it is later removed or stops being a treasurer.

**Client:** Fine.

**17.** Limit changed halfway: if a claim has one approval and the second-approval limit is then raised above its amount, it stays waiting until a different treasurer approves it.

**Client:** Fine.

**18.** Limit lowered later: claims already fully approved stay approved.

**Client:** Fine.

**19.** Turning down after one approval: a treasurer can reject a claim that has only its first approval, including the treasurer who gave that approval.

**Client:** Fine.

**20.** Sending back a rejected claim: it needs all its approvals afresh.

**Client:** Fine.

**21.** Checks on sending back: the corrected claim must pass the same receipt, amount, category and duplicate checks as a new one, against the settings on that day.

**Client:** Fine.

**22.** No deadline: a rejected claim can be corrected and sent back at any time.

**Client:** Fine.

**23.** Spotting duplicates: two descriptions count as the same even if their capitals or spacing differ.

**Client:** Capitals don't matter, and neither do spaces at the ends. Spaces inside the description still count.

**24.** Own digest entries: the daily digest lists a treasurer's own waiting claims too, marked as needing someone else.

**Client:** Fine.

**25.** Approved but unpaid: these are left out of the daily digest.

**Client:** Fine.

**26.** Missed times: if the service is switched off at 18:00, that day's digest goes when it is next started that same day.

**Client:** Fine.

**27.** Overdue timing: the 10 days are counted from the final approval.

**Client:** Fine.

**28.** Examiner's own spending: someone marked as examiner cannot send in claims.

**Client:** Fine.

**29.** Examiner's view: the examiner can see each claim's history and download the spreadsheet file, but cannot see the member list or settings and gets no digest.

**Client:** The examiner can read `GET /settings` and `GET /summary` as well as the export. They still can't change anything.

**30.** History: a member can see the full history of their own claim, including which treasurer did each step.

**Client:** Fine.

**31.** Someone else's claim: a member who asks for it is told there is no such claim.

**Client:** Fine.

**32.** Member list: only treasurers can see members' names and email addresses.

**Client:** Fine.

**33.** Correcting details: a treasurer can change a member's name or email address, after which that person's old login links and sessions stop working.

**Client:** Fine.

**34.** Shared addresses: each person needs their own email address, ignoring capitals, so a second person with the same one is refused.

**Client:** Fine.

**35.** Adding someone back: adding a removed person's email address again restores the same person, with their old claims.

**Client:** Fine.

**36.** Removed member's rejected claim: it stays rejected, because they can no longer log in to send it back.

**Client:** Fine.

**37.** Too many login emails: after 5 requests for one address within an hour, further requests are refused with a message to try again later.

**Client:** Fine.

**38.** Spreadsheet by year: the download includes all years unless a financial year is chosen, and a chosen year goes by the date the money was spent.

**Client:** Fine.

**39.** Dropped or renamed categories: claims already sent keep the category name they were sent with, both on screen and in the spreadsheet file.

**Client:** Fine.

**40.** Missing category list: if `categories.txt` is not there, the service starts with your seven categories.

**Client:** Fine.

**41.** Amounts: zero, negative amounts and fractions of a penny are refused.

**Client:** Fine.

**42.** Required words: a claim with an empty description, a rejection with an empty reason or a payment with an empty bank reference is refused.

**Client:** Fine.

**43.** Payment date: a `paid_on` date in the future, or before the money was spent, is refused.

**Client:** Fine.

**44.** Counting days: the 60th day after spending is still in time, and dates are judged by the UK calendar.

**Client:** Fine.

**45.** Claim emails: the approval email names the claim and amount, the rejection email also gives the reason, and the paid email also gives the date and bank reference.

**Client:** Fine.

**46.** Other events: no email is sent when a claim is withdrawn or sent back, or when an ordinary member is added or removed.

**Client:** Fine.

**47.** Refusals: anything refused comes back with a short plain-English sentence saying why, for the screens to show.

**Client:** Put the sentence in `reason`. When one input is at fault, also name it in `field`, for example `amount`, `description`, `spent_on` or `token`, so the screen can put the message beside the right box.

**48.** Claim numbers: they run 1, 2, 3 and so on, and are never reused.

**Client:** No. A claim number is the year and a count, like `2027-001`, and it is the claim's `id`, a string. The count starts again each calendar year, and a number is never used twice. It matches the paper forms in my folder.

**49.** Starting off: the service begins with no old claims and no member list, so treasurers add members one at a time and past spreadsheet entries are not loaded.

**Client:** Fine.

**50.** First treasurer's name: their email address is shown as their name until it is corrected.

**Client:** Fine.

**51.** Keeping records: claims, names and email addresses are kept indefinitely, including those of former members.

**Client:** Fine.

**52.** No expiry: a claim nobody acts on stays waiting.

**Client:** Fine.

**53.** Payments: the service stores no bank details and handles only one full payment per claim, with no part payments or bank files.

**Client:** Fine.

**54.** Claiming for others: a treasurer cannot send in a claim on another member's behalf.

**Client:** Fine.

**55.** Households: the service does not know who is related, so a treasurer can approve a partner's claim.

**Client:** Fine.

**56.** Scope: the service is for your one group, in pounds only.

**Client:** Fine.

**57.** Email wording: changing what the emails say needs a developer.

**Client:** Fine.

**58.** Mail service trouble: if the web host's mail command fails, the claim action still goes through and the service keeps trying to send that email.

**Client:** Fine.

**59.** Website address: login links use `https://garden.example` until whoever hosts the service changes it in the setup.

**Client:** Fine.

# The names a developer sent the client, and what the client said

**1.** Setting: `receipt_from` is stored in `DATA_DIR/settings.json`, takes a string of pounds with two decimals, and defaults to "10.00".

**Client:** Fine.

**2.** Setting: `second_approval_over` is stored in `DATA_DIR/settings.json`, takes a string of pounds with two decimals, and defaults to "100.00".

**Client:** Fine.

**3.** Setting: `largest_claim` is stored in `DATA_DIR/settings.json`, takes a string of pounds with two decimals, and defaults to "500.00".

**Client:** Fine.

**4.** Setting: `claim_window_days` is stored in `DATA_DIR/settings.json`, takes a whole JSON number of days (0 or more), and defaults to 60.

**Client:** Fine.

**5.** Setting: `mileage_rate` is stored in `DATA_DIR/settings.json`, takes a string of pounds per mile with two decimals (above zero), and defaults to "0.45".

**Client:** Fine.

**6.** Setting: the website address in login links is the environment variable `SITE_URL`, takes a base URL, and defaults to `https://garden.example`, giving `<SITE_URL>/login?token=<token>`.

**Client:** Fine.

**7.** `GET /settings` returns a flat object `{"receipt_from", "second_approval_over", "largest_claim", "claim_window_days", "mileage_rate"}`.

**Client:** Fine.

**8.** `PUT /settings` takes any one or more of those five keys, leaves the others unchanged, and returns 200 with the full settings object.

**Client:** Fine.

**9.** New endpoint: `GET /members`, for treasurers only, returns `{"members": [...]}`, including removed members.

**Client:** Fine.

**10.** Each entry in the member list is `{"id": integer, "name", "email", "treasurer": boolean, "examiner": boolean, "removed": boolean}`.

**Client:** Fine.

**11.** New endpoint: `PATCH /members/{id}`, for treasurers only, takes any of `{"name", "email", "treasurer", "examiner"}` and returns 200 with the updated member entry.

**Client:** Fine.

**12.** New endpoint: `GET /categories`, for anyone logged in, returns `{"categories": ["Seeds and plants", ...]}` in the order of `categories.txt`.

**Client:** Fine.

**13.** `GET /summary`, for treasurers and the examiner, returns `{"year": integer or null, "categories": [...], "total": {"submitted", "approved", "paid"}}`, with money as two-decimal strings.

**Client:** No. `GET /summary` gives three sums, `{"waiting", "owed", "paid"}`, each a string like "25.00" and exact to the penny. Waiting is undecided claims, owed is approved but not paid, and paid is paid this year. It's the first thing asked at every committee meeting.

**14.** Each entry in the summary's `categories` is `{"category", "submitted", "approved", "paid"}`, giving the total amount currently in each of those statuses, with rejected and withdrawn claims left out.

**Client:** Fine.

**15.** `GET /summary` and `GET /export/claims.csv` accept the optional query `?year=2026`, meaning spend dates from 1 April 2026 to 31 March 2027; without it, all years are included.

**Client:** Not for the summary. Its `paid` counts claims paid in the current group year, 1 April to 31 March, going by the date paid. That's the year in our constitution.

**16.** Every claim also has `member_name` and `category`, plus `receipt` and `miles` (whole number), which are null when not used.

**Client:** Fine.

**17.** Every claim also has `rejection_reason`, `paid_on` and `reference`, each null when it does not apply to the claim's current status.

**Client:** Fine.

**18.** Every claim also has `approvals`, a list of `{"member_id", "name", "at"}` for the approvals currently counting, emptied when a rejected claim is resubmitted.

**Client:** Fine.

**19.** Each entry in a claim's `history` is `{"at": time, "member_id", "name", "action", "reason": string or null}`.

**Client:** No. Each `history` entry is `{"at", "by", "what"}`: `at` is an ISO 8601 time and `by` is the member id. The examiner asks every year who did what and when.

**20.** The history `action` is one of `"submitted"`, `"approved"`, `"rejected"`, `"resubmitted"`, `"withdrawn"` or `"paid"`.

**Client:** Call the field `what`, not `action`. It is one of `submitted`, `first approval`, `approved`, `rejected`, `paid`, `withdrawn` or `resubmitted`. Use `first approval` for the first of two approvals on a claim over £100.

**21.** `POST /claims/{id}/resubmit` takes the same body as `POST /claims` as a complete replacement of the claim's details, so an optional field left out is cleared.

**Client:** No. Resubmit may change `amount`, `description`, `spent_on`, `receipt`, `category` or `miles`, and anything not sent stays as it was.

**22.** The approve, reject, paid, withdraw and resubmit calls each return 200 with the whole updated claim.

**Client:** Fine.

**23.** `POST /login/request`, `POST /logout` and `DELETE /members/{id}` return an empty object `{}` on success.

**Client:** Fine.

**24.** `POST /login` also returns `"examiner": true or false`, and its `member_id` is an integer.

**Client:** Fine.

**25.** A refused call returns `{"reason": "<sentence>"}`, adding `"field"` only when one input is at fault and `"duplicate_of": "<claim id>"` only for a duplicate.

**Client:** Fine.

**26.** The email sent to every treasurer when someone becomes, stops being or is removed as a treasurer has kind `"treasurer_change"`.

**Client:** Fine.

**27.** The email sent to every treasurer when a setting changes has kind `"settings_change"`.

**Client:** Fine.
