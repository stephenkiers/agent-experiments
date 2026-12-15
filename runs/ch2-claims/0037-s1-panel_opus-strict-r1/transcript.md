# Questions put to the client, and the client's answers

**Q1.** Should an ordinary member see only their own claims in GET /claims and GET /claims/{id}, while treasurers see everyone's, and might that change later?

**A.** Yes. A member sees only their own claims and treasurers see all of them, because what people spend and what they get turned down for is their own business. Whether that changes later I haven't thought about.

**Q2.** May a treasurer approve, reject or mark paid their own claim, or must a different treasurer do it (and what if there is only one treasurer)? Must the treasurer who pays be different from the one who approved?

**A.** A treasurer can't approve their own claim; another treasurer has to. The treasurer buys more than anyone, and it must not look as if they pay themselves. Rejecting or paying their own claim, the one-treasurer case, and whether the payer must differ from the approver I haven't thought about. Your call.

**Q3.** Is there a minimum amount (must it be more than £0.00) or maximum for a single claim, is there an amount above which a second treasurer must approve, and should such limits be settings you can change without a code change?

**A.** It has to be more than £0.00, and the most for one claim is £500.00, because anything bigger goes to a committee vote and is paid by invoice. Over £100.00 needs two different treasurers to approve, like the bank mandate. £100.00 exactly needs one. Both are settings a treasurer can change without a developer, `largest_claim` and `second_approval_over`, since the committee votes on them each year.

**Q4.** Should claims with a spent_on date in the future be refused, and is there a limit on how old a purchase can be when claimed (e.g. 90 days)? Should you be able to change that limit yourselves?

**A.** Yes, a spend date in the future is refused. A claim must come in within 60 days of the spend, counted in UK dates, and day 60 is still in time, because otherwise last summer's claims turn up after the accounts are closed. A treasurer can change it with the setting `claim_window_days`.

**Q5.** Can a member edit or withdraw their own claim while it is still 'submitted', and if withdrawn, should it vanish or show as a separate status?

**A.** A member can withdraw their own claim while it's still `submitted`, with `POST /claims/{id}/withdraw`. It stays and shows as `withdrawn`, and nothing more can happen to it. That saves the treasurer a rejection. Editing a submitted claim I haven't thought about. Your call.

**Q6.** Can a decision be changed afterwards (un-approve before payment, un-reject, undo a mistaken 'paid'), and can a rejected claim be reopened, sent back for changes, or resubmitted, or must the member make a fresh claim?

**A.** An approved claim can still be rejected, with a reason, until it's paid, because mistaken approvals happen. A paid claim is final, since the service can't get the money back. A rejected claim can be corrected and sent again by its member with `POST /claims/{id}/resubmit`, and it keeps its number so there's one number per purchase. Earlier approvals don't carry over.

**Q7.** When a member is removed, what happens to their claims: should submitted or approved-but-unpaid ones stay payable, be cancelled, or block the removal, and should their past claims stay visible to treasurers for the accounts?

**A.** Their claims stay. They can still be approved and paid, and the mails still go to that person's old address, because the group still owes them the money. Their name still shows in the export.

**Q8.** When a member is removed, should their existing sessions and unused login links stop working immediately?

**A.** A removed member can't log in or send new claims any more. Beyond that, your call.

**Q9.** How long should an emailed login link stay valid, should it work only once, should a new link cancel earlier unused ones, and should the validity period be an easily changed setting?

**A.** Thirty minutes, and once only. This is about money, and half an hour is enough to find the email. Asking for a new link ends that person's older unused ones, because people ask three times and then click the oldest mail. Whether the thirty minutes is a setting I haven't thought about.

**Q10.** How long should a login session last (fixed time or after inactivity), must sessions survive a server restart, can a member be logged in on several devices, and should there be a 'log out everywhere' option?

**A.** A treasurer's session lasts 8 hours, because they may use the shared laptop in the hall. A member's lasts 30 days, so they aren't logging in on their phone every time. `POST /logout` ends one at once. Surviving restarts, several devices and logging out everywhere I haven't thought about. Your call.

**Q11.** Can a treasurer promote an existing member to treasurer or demote one (beyond setting it when adding), remove another treasurer, and must at least one treasurer always remain (including refusing to remove oneself if last)?

**A.** The last treasurer can't be removed, including removing themselves. With no treasurer nobody can approve or add one, and it would need the developer. With two, one can remove the other. Promoting or demoting I haven't thought about.

**Q12.** Should the claim record who approved, rejected and paid it and when, keeping a full history of every change, and who should be able to see it?

**A.** Yes. The claim carries its `history`, with each step's when, who and what, because the examiner asks this every year. Who sees it beyond whoever can see the claim I haven't thought about.

**Q13.** Is a reason required when rejecting, should it be included in the email and shown on the claim, who may see it, and is there a length limit on it and on descriptions (and may a description be empty)?

**A.** A reason is required, and a blank one is refused. The `rejected` mail carries it word for word, because the reason is what lets the member fix it. A description can't be empty and can be at most 140 characters, which is the width of the spreadsheet column. The rest I haven't thought about. Your call.

**Q14.** When a claim is submitted, should treasurers be emailed (all of them, with claimant name and amount), and should the member get a confirmation of receipt?

**A.** No mail to treasurers when a claim comes in. Each treasurer gets one mail a day at 18:00 UK time, kind `digest`, listing the claims waiting, and none on a day with nothing waiting. After the plant sale twenty claims come in an hour. A confirmation to the member I haven't thought about.

**Q15.** Should anything happen on a timer — reminding treasurers (or the member) about claims left undecided, reminding about approved-but-unpaid claims, or expiring old claims — and after how many days?

**A.** When a claim has been approved for 10 days and still isn't paid, each treasurer gets one mail of kind `overdue` naming it, once per claim, and not the member. Approving feels like finishing, and then the transfer gets forgotten. Expiring old claims I haven't thought about.

**Q16.** When marking paid, should the treasurer record the payment date, method (bank transfer, cash) or reference that the member sees in the 'paid' email, and do treasurers need members' bank details stored or is that handled outside the system?

**A.** They must give the bank `reference`, and may give `paid_on`; without it it's today. The claim shows both and the `paid` mail carries the reference, because without it nobody can match the claim to the bank statement. Method and bank details I haven't thought about.

**Q17.** If someone requests a login link for an email that isn't a member, should the reply look identical to a real member's (200, nothing sent) so outsiders can't discover who is a member?

**A.** No. They get a 404 and a line telling them to ask the treasurer, and no mail goes. The membership list is on the hall noticeboard anyway, and a silent "check your email" leaves people waiting for a mail that never comes.

**Q18.** Should login-link requests be limited per email address (e.g. a few per hour) to stop someone flooding a member's inbox?

**A.** I haven't thought about that. Your call.

**Q19.** Should emails about a claim include the amount, description and date so members recognise it, or just a short notice to log in, given descriptions might contain bank details or other personal information?

**A.** The subject of the `approved`, `rejected` and `paid` mails has the claim's number and the amount written like `£37.25`. "Your claim was approved" three times over tells nobody anything. The rest I haven't thought about.

**Q20.** Should claims show the member's name (and email) alongside member_id, and should member names and emails be visible to other members or only to treasurers?

**A.** I haven't thought about that. Your call.

**Q21.** Do members need to attach receipts or a receipt reference, and might claims need extra fields such as a category or budget line, project, or shop name?

**A.** A claim of £10.00 or more must say where its receipt is, as a short text in `receipt`, like "paper, in the green tin". Under that no receipt is asked for, because nobody keeps the receipt for a ball of twine. The limit is the setting `receipt_from`. Each claim also has a `category` from a list in `categories.txt` that a treasurer can edit, because the accounts are reported by category. Project or shop I haven't thought about.

**Q22.** Should emails be treated as case-insensitive, and should adding a member whose email already exists (any capitalisation) be refused?

**A.** I haven't thought about that. Your call.

**Q23.** Can a removed member's email be added again later, and should they then see their old claims?

**A.** I haven't thought about that. Your call.

**Q24.** Should GET /claims support filtering (e.g. by status or member), should it be sorted newest-first or oldest-first, and should treasurers be able to approve or pay several claims at once?

**A.** Yes, filter by status with `GET /claims?status=approved`. Every list is oldest first, by when the claim was sent in, because claims are paid in the order they came in. Filtering by member and acting on several at once I haven't thought about.

**Q25.** Can a claim be marked paid straight from submitted, should repeating an action on a claim already in that state be harmless (200, no second email) or refused, and if two treasurers act at nearly the same moment should the first win?

**A.** Two treasurers marking the same claim paid at the same moment pay it once, with one change and one mail. They often work through the list on the same evening. The rest I haven't thought about. Your call.

**Q26.** Do you want a treasurer summary (e.g. total owed in approved-but-unpaid claims), exports such as CSV, or reports like totals per member or per month for the annual accounts?

**A.** Yes to both. `GET /summary` gives three sums, `waiting`, `owed` and `paid` this year, for treasurers and the examiner, because it's the first thing asked at every committee meeting. `GET /export/claims.csv` gives every claim in exactly the spreadsheet's columns: `number,member,category,spent_on,amount,status,paid_on,reference`. Per-member or per-month reports I haven't thought about.

**Q27.** How long should claims, members' data and outbox emails be kept, and when a member is removed should their name and email be erased or kept with their old claims?

**A.** A removed member's name stays with their old claims and still shows in the export. How long things are kept I haven't thought about.

**Q28.** Should adding a member send them a welcome email explaining how to log in and claim?

**A.** I haven't thought about that. Your call.

**Q29.** Can a treasurer submit claims on behalf of a member who can't use email?

**A.** I haven't thought about that. Your call.

**Q30.** Should every treasurer be notified when another treasurer approves, rejects or pays a claim, as a check against misuse?

**A.** I haven't thought about that. Your call.

**Q31.** Will you need more roles beyond member and treasurer, such as a second signatory or an auditor who can see everything but not approve?

**A.** Yes, the independent examiner. They can read every claim and change nothing. Add them as a member with `"examiner": true`. Today checking the accounts means printing everything.

**Q32.** Will claims ever be in a currency other than pounds, or need splitting across budget categories or projects?

**A.** I haven't thought about that. Your call.

**Q33.** Should a member be able to change their own email address, or only a treasurer?

**A.** I haven't thought about that. Your call.

**Q34.** Should members be able to see or download all data held about them, for data-protection requests?

**A.** I haven't thought about that. Your call.

**Q35.** Is it acceptable for the server to log email addresses and login tokens, or must these be kept out of logs?

**A.** I haven't thought about that. Your call.

**Q36.** Should there be a limit on how many claims a member can submit in a day, to prevent spam or abuse?

**A.** I haven't thought about that. Your call.

**Q37.** Should treasurers be able to see the list of members and outgoing emails, to check whether someone was sent their login link?

**A.** I haven't thought about that. Your call.

**Q38.** Who should be told if sending emails or saving data fails — is there an admin address for alerts, or is a log file enough?

**A.** I haven't thought about that. Your call.

**Q39.** Will you want to edit email wording yourselves in plain files, and might emails later go through a real mail service or notifications be sent another way (e.g. text messages)?

**A.** How mail is sent will change, because we're moving to the web host's mail service next year. When `MAIL_COMMAND` is set, each mail goes to that command as JSON on its standard input, and nothing is written to the outbox. A non-zero exit means it failed. Editing the wording and text messages I haven't thought about.

**Q40.** Roughly how many claims a year do you expect, could the service later serve other garden groups with separate data, and should the site address in login links (garden.example) be a setting?

**A.** I haven't thought about that. Your call.

**Q41.** For a claim over the second-approval limit (£100.00), what status should it show after the first approval (still "submitted", a distinct "partly approved", or something else), and may it be marked paid only after the second? When the group has only one treasurer, how should that treasurer's own claims and claims over the limit get approved: refused with a message, or some other way through?

**A.** After the first approval it still shows `submitted`, and the member isn't told until a second, different treasurer approves. Both use the same call, `POST /claims/{id}/approve`, and the first one answers 200. Whether it can be marked paid before the second approval, and the one-treasurer case, I haven't thought about. Your call.

**Q42.** Can a treasurer reject or mark paid their own claim, or must another treasurer do both, as with approving? Must the treasurer who marks a claim paid be different from both the claimant and the treasurer(s) who approved it? If a treasurer approves a claim over the limit and is then removed or demoted before the second approval, should their approval still count, and should they still appear in the claim's history?

**A.** I haven't thought about any of that. Your call.

**Q43.** Can the examiner also be a treasurer, or send in their own claims, or should the role be kept separate to stay independent? Should the examiner receive the digest and overdue mails, see /summary and /export/claims.csv, and have an 8-hour session like a treasurer or 30 days like a member? Who may add or remove the examiner, and should others be told when that happens?

**A.** The examiner is not a treasurer. They can read every claim, `/summary`, `/settings` and the export, and they can change nothing. The rest I haven't thought about. Your call.

**Q44.** Can one treasurer alone make someone a treasurer, change a role, or change the settings and categories, or must a second treasurer confirm? Otherwise one treasurer could add a second address of their own, or raise second_approval_over, to skip the second approval. Should every treasurer and the examiner get an email for such changes, and should they be kept in a permanent audit log the examiner can read, showing who, when, and the old and new values?

**A.** One treasurer can change the settings without a developer, and the change applies at once, because the committee votes on these at the annual meeting. A second treasurer confirming it, mails about it, and an audit log I haven't thought about. Your call.

**Q45.** How should a treasurer change the settings (largest_claim, second_approval_over, claim_window_days, receipt_from) and the category list: through API calls such as GET/PUT /settings and /categories with JSON values like "500.00", or by editing files in DATA_DIR? When a setting changes, do claims already sent in keep the rules from when they were submitted, or follow the new values? For example, does a £150 claim with one approval still need a second after second_approval_over rises to £200?

**A.** Settings go through `GET /settings` and `PUT /settings`. Money values are strings like `"500.00"` and `claim_window_days` is a whole number, and anything that makes no sense is refused with nothing changed. Categories are a plain file, `categories.txt` beside `server.py`, one per line, read when the server starts. The approval limit is tested when each approval is given, against `second_approval_over` as it is at that moment.

**Q46.** Is a category required on every claim, and should members be able to fetch the current list to choose one? If a category is removed from the list, do existing claims keep it unchanged, and can they still be approved, resubmitted with that category, and exported?

**A.** A category isn't required. A claim with none shows as `other`, and one that isn't on the list is refused. Anyone logged in can fetch the list with `GET /categories`, which gives `{"categories": [...]}`. What happens to claims when a category is taken off the list I haven't thought about. Your call.

**Q47.** For GET /summary, does 'waiting' mean submitted and not yet decided, and does 'owed' mean approved but unpaid, both covering all years? Is 'paid this year' the calendar year or a financial year (starting when, and might that change), in UK time, counted by paid_on or by when it was marked paid? Should members see /summary and the CSV export, or only treasurers and the examiner?

**A.** `waiting` is claims sent in and not yet decided, and `owed` is approved but not paid. The year for `paid` is the group's year, 1 April to 31 March, because that's what the constitution says. Only treasurers and the examiner see `/summary` and the export, not members. Whether waiting and owed cover all years, and paid_on versus when it was marked, I haven't thought about.

**Q48.** Does the 18:00 digest list only claims waiting for a first decision, or also claims waiting for a second approval and claims approved but unpaid? Should a treasurer's digest leave out their own claims and the claims they have already approved? If the server was down at 18:00, should missed digests be sent as one catch-up mail, one per missed day, or skipped? Should a newly added treasurer get digests and overdue mails from the next run?

**A.** A claim over £100.00 that has only one approval is still waiting, so it's listed in the `digest`. The rest I haven't thought about. Your call.

**Q49.** Does the 10-day overdue mail count from the final approval (the second one for large claims)? Is it exactly 10×24 hours or 10 UK calendar days, and is it sent at a set time such as with the 18:00 digest? If a claim is rejected, resubmitted and approved again, can it trigger a fresh overdue mail?

**A.** Yes, the ten days run from the approval that made the claim `approved`, so for a big claim that's the second one. It's ten days from that moment and isn't tied to the digest. A rejected, resubmitted and re-approved claim getting a fresh `overdue` mail I haven't thought about.

**Q50.** On resubmit, can the member change every field (amount, description, spent_on, category, receipt)? Is the 60-day window still measured from the spend date, so a claim rejected late might be too old to resubmit?

**A.** They can change `amount`, `description`, `spent_on`, `receipt`, `category` or `miles`, and whatever isn't sent stays as it was. The 60 days aren't counted again on a resubmit, so a late rejection doesn't make it too old.

**Q51.** Should paid_on be refused if it is in the future or earlier than the claim's approval or spend date? Should a bank reference used on two claims, or a new claim matching an earlier one (same amount and spend date), be refused or flagged? Should the paid mail include the amount, paid_on and claim number so the member can match it to their bank statement?

**A.** Bounds on `paid_on` and a bank reference used twice I haven't thought about. A new claim from the same member with the same amount, spend date and description, while the first isn't rejected or withdrawn, is refused with a 409 and `duplicate_of` naming the first claim, because paying twice is the mistake that's hard to undo. The `paid` mail carries the bank reference, and its subject has the claim's number and the amount written like `£37.25`.

**Q52.** When MAIL_COMMAND fails (non-zero exit) for a login link or a claim action, should the member see an error straight away, or should the action succeed with the mail retried later? If retried, how often and for how long? Should the server fall back to the outbox, and should failures be shown somewhere a treasurer can see them?

**A.** A mail that can't be sent doesn't undo the action. The action succeeds, and the mail waits and is tried again at least once a minute until it goes, and it goes once, even across a restart. With `MAIL_COMMAND` set nothing goes to the outbox. Showing failures to a treasurer I haven't thought about.

**Q53.** Should a treasurer be able to change an existing member's name, email, or treasurer/examiner role? Since login links go to the email address, should an email change be refused, need a second treasurer, or send a notice to the old address? Should demoting the last treasurer be refused, as removing them is?

**A.** I haven't thought about that. Your call.

**Q54.** In the CSV export, should 'member' be the member's name or email, 'number' the claim id, and 'amount' written as 12.50 without the £ sign? Might the columns change with your spreadsheet, so they should be easy to change, for example as a setting?

**A.** `member` is the member's name and `number` is the claim's id. `amount` is written the way the service shows it, like `12.50`. The columns won't change, because the year-end accounts are done in that spreadsheet.

**Q55.** Which of these should be changeable rather than fixed in code: the digest time and overdue period, the login link lifetime and session lengths, the number of approvals above the limit, the site address in login links (e.g. an environment variable), and email wording (e.g. template files in DATA_DIR)? Who will back up DATA_DIR, or should the service keep periodic copies itself, and how many?

**A.** I haven't thought about that. Your call.
