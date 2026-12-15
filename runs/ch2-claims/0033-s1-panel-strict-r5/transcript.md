# Questions put to the client, and the client's answers

**Q1.** Should a member see only their own claims in GET /claims and GET /claims/{id}, with treasurers seeing all, or can any logged-in member see everyone's claims? Might this be restricted later?

**A.** A member sees only their own claims, and treasurers see all of them. What people spend, and what they get turned down for, is their own business.

**Q2.** Can the treasurer undo or correct a decision (reverse an approval or rejection, or reverse 'paid')? Can a rejected claim be reopened or resubmitted? Or should status changes only move submitted→approved/rejected and approved→paid?

**A.** An approved claim can still be rejected, with a reason, until it is paid, because mistaken approvals happen. A paid claim is final, since the service can't get the money back. A rejected claim can be corrected and sent again by its member, keeping its number, with `POST /claims/{id}/resubmit`.

**Q3.** Can a treasurer mark a claim paid directly from submitted, or must it be approved first?

**A.** I haven't thought about that. Your call.

**Q4.** Should a treasurer be allowed to approve, reject or pay their own claim, or must a different treasurer do it (unless they are the only one)?

**A.** A treasurer cannot approve their own claim. Another treasurer has to, with no exception. The treasurer buys more than anyone and it must not look as if they pay themselves. I haven't thought about rejecting or paying their own.

**Q5.** Can a treasurer make other members treasurers or demote them (e.g. POST /members with treasurer true), and who may do this? Must at least one treasurer always remain, so the last one cannot be removed?

**A.** Who may make or demote treasurers I haven't thought about, so that's your call. The last treasurer cannot be removed, though. With no treasurer nobody can approve or add one, and it would need the developer.

**Q6.** When a member is removed, what happens to their existing claims (including open or approved-but-unpaid ones)? Should the claims be kept on record and still payable, cancelled, or should deletion be blocked?

**A.** Their claims stay. They can still be approved and paid, and the mails still go to that person's old address. They left the group, but the group still owes them the money.

**Q7.** Should a removed member lose access immediately (sessions and unused login links invalidated)?

**A.** A removed member can't log in or send new claims. Beyond that I haven't thought about it. Your call.

**Q8.** How long should a login link stay valid, and should it be single-use? (Suggested: 15 minutes, single-use, configurable.)

**A.** Thirty minutes, and once only. This is about money, and half an hour is enough to find the email.

**Q9.** How long should a session last before the member has to log in again? (Suggestions: 24 hours or 7 days, configurable.)

**A.** A treasurer's session lasts 8 hours, because they may use the shared laptop in the hall. A member's lasts 30 days, so nobody on their own phone has to log in each time.

**Q10.** If an unknown or removed email requests a login link, should we reply identically (e.g. 200 with no email sent) so we don't reveal who is a member, or tell them they're not a member?

**A.** Tell them. Give a 404 with a line telling them to ask the treasurer, and send no mail. The membership list is on the hall noticeboard anyway, and a silent 'check your email' leaves people waiting for nothing.

**Q11.** What are the allowed claim amounts: minimum and maximum (e.g. a £1000 cap), and should zero, negative, more-than-two-decimal or oddly formatted amounts like '12.5' or '£12.50' be refused or tidied up?

**A.** Zero and negative amounts are refused. The largest claim is £500.00 and anything bigger is refused, because those go to a committee vote. That is the setting `largest_claim`. Take amounts as people write them, so '£12.5' becomes 12.50, but refuse a third decimal or a comma rather than rounding. Rounding someone's money without telling them loses trust.

**Q12.** Should a claim be refused if spent_on is in the future or older than some limit (e.g. 3 months, 6 months, 1 year, or outside the financial year)?

**A.** A claim must be sent within 60 days of the spend date, and day 60 is still in time. A future date is refused. Claims from last summer otherwise turn up after the accounts are closed. The setting is `claim_window_days`.

**Q13.** Is a rejection reason required, and should the member see it in the rejection email and on the claim?

**A.** Yes, a reason is required, and a blank one is refused. The `rejected` mail carries it word for word. A bare 'rejected' just makes the member phone.

**Q14.** Should treasurers be emailed when a new claim is submitted, and if so all treasurers or just one? Should any other parties get emails?

**A.** No mail when a claim comes in. Each treasurer gets one mail a day at 18:00 UK time, kind `digest`, listing the claims waiting, and none on a day with nothing waiting. After the plant sale twenty claims come in an hour.

**Q15.** Can a member edit or withdraw their own claim before it is decided, and if so should the treasurer be told?

**A.** A member can withdraw their own claim while it is still submitted, with `POST /claims/{id}/withdraw`. It then shows as `withdrawn` and nothing more happens to it. Editing and telling the treasurer I haven't thought about.

**Q16.** If a claim is approved or paid twice, or two treasurers act on the same claim at the same moment, is it fine that the first wins and the other gets a 409 error?

**A.** What matters is that it is paid once: one change and one mail to the member, and nothing breaks. How the second caller is answered is your call. A second approval from the same treasurer simply changes nothing.

**Q17.** If the server restarts, must all members, sessions, claims, unused login links and unsent emails survive (everything persisted under DATA_DIR)?

**A.** Yes. Everything survives a restart, including mail still waiting to go.

**Q18.** If TREASURER_EMAIL changes between restarts, should the new address also become a treasurer, with the old one left as is?

**A.** I haven't thought about that. Your call.

**Q19.** Can a removed member be re-added later with the same email, and if so do they get their old claims back? Can they receive login emails in the meantime?

**A.** I haven't thought about that. Your call.

**Q20.** If a treasurer adds a member whose email already exists, or differs only by upper/lower case, should it be refused?

**A.** I haven't thought about that. Your call.

**Q21.** Should login requests be rate-limited per email address and overall (e.g. 5 per hour), and should an earlier unused link stop working when a new one is requested?

**A.** I haven't thought about rate limits. Your call. On the earlier link, yes: only the newest link works, and asking again ends the older unused ones. People ask three times and then click the oldest mail.

**Q22.** Do you want an audit trail (who approved, rejected or paid, and when) recorded and visible on the claim or to the treasurer, and how long should it be kept?

**A.** Yes. Each claim carries its `history`, every step with when, who and what. The examiner asks this every year. How long to keep it I haven't thought about.

**Q23.** Should marking a claim paid record extra detail such as payment date, method or reference (and batch payments), and should it appear in the paid email, or should it just flip the status?

**A.** The treasurer must give the bank reference and may give the date paid, which defaults to today. Call them `reference` and `paid_on`. The `paid` mail carries the reference, because without it nobody can match a claim to the bank statement. Method and batches I haven't thought about.

**Q24.** Do claims need receipts, photos or other attachments, or categories/budget lines, or is a description enough for now?

**A.** A claim of £10.00 or more must say where its receipt is, as a short text in `receipt`, and under £10.00 none is asked for. Nobody keeps the receipt for a ball of twine. It's words, not a photo. Each claim also has a category from `categories.txt` beside `server.py`, which a treasurer can edit, and a claim with none is `other`.

**Q25.** Is there an approval threshold (e.g. claims over £X need a second approver)?

**A.** Yes. Over £100.00 needs two different treasurers, and £100.00 exactly needs one. It is the same rule as the bank mandate. The setting is `second_approval_over`.

**Q26.** Is there a limit on how many claims or how much money one member can claim per month?

**A.** I haven't thought about that. Your call.

**Q27.** Should duplicate-looking claims (same member, amount, date, description) be blocked, flagged or simply allowed?

**A.** Blocked, while the first one is not rejected or withdrawn. Refuse it with a 409 and `duplicate_of` naming the first claim. Paying twice is the mistake that is hard to undo.

**Q28.** Should an approved claim that stays unpaid trigger a reminder (to the treasurer or member), after how many days and how often?

**A.** Yes. After 10 days approved and unpaid, each treasurer gets one mail of kind `overdue` naming the claim. It goes once per claim, and not to the member. Approving feels like finishing, and the transfer gets forgotten.

**Q29.** Are member names and email addresses visible to other members, or only to the treasurer?

**A.** I haven't thought about that. Your call.

**Q30.** Is the fixed login-link domain garden.example acceptable, or should the base URL be configurable?

**A.** I haven't thought about that. Your call.

**Q31.** Should descriptions and request bodies have size limits (e.g. 500–1000 characters for descriptions, 10 KB for bodies)?

**A.** A description is at most 140 characters, because that's the width of the column in the spreadsheet. Request body limits are up to you.

**Q32.** What should the emails contain (amount, description, claim date), and should wording and templates be editable separately from code, or channels such as SMS or digests be supported later? Is plain-English wording from the group fine?

**A.** The one that matters most to me is that the `rejected` mail carries the reason word for word, so the member can fix it. Ask me about specifics.

**Q33.** Should members get an email confirming a claim was submitted, and a welcome email with a login link when they are added?

**A.** I haven't thought about that. Your call.

**Q34.** Do you need an explicit logout call to end a session?

**A.** Yes. `POST /logout` ends a session at once.

**Q35.** Do the screens need filtering (by status or member), paging, newest-first ordering, or a CSV export of claims for the books?

**A.** Filter by status with `GET /claims?status=approved`. Lists are oldest first, by when the claim was sent in, because claims are paid in the order they came. A CSV export is wanted, at `GET /export/claims.csv` with exactly the spreadsheet's columns, for treasurers and the examiner only. Paging I haven't thought about.

**Q36.** Should error messages be in plain, friendly language that the front-end can show directly to members?

**A.** Yes. Every refusal has `reason`, a plain sentence a member could be shown. When one input is at fault it also has `field` naming it, so the screen can put the message beside the right box.

**Q37.** Is pounds-only, with amounts stored as integer pence, safe to assume, or might other currencies or different rounding be needed?

**A.** Pounds and pence only. An amount with a third decimal is refused, never rounded. How you store it is up to you.

**Q38.** Which claim rules are likely to change soon (maximum amount, age limit on spent_on, receipts required, second approver), so they can be kept in one easily editable place?

**A.** The money limits and day counts should be settings a treasurer can change without a developer: `receipt_from`, `second_approval_over`, `claim_window_days`, `largest_claim` and `mileage_rate`. A change should apply at once and be kept. The committee votes on these at the annual meeting.

**Q39.** Do you expect more roles later (e.g. a bookkeeper who marks claims paid, a committee member who approves), so permissions should be a role-to-action table rather than a simple treasurer flag?

**A.** There is a third kind of person now: the independent examiner. They can read every claim and change nothing, and they are added with `"examiner": true`. How you model it in the code is up to you.

**Q40.** For claims over £100.00 that need two treasurers: does the claim stay 'submitted' after the first approval and become 'approved' only after the second, from two different treasurers (a repeat approval by the same treasurer is ignored)? Does the member get the 'approved' mail only after the second approval? Is the £100.00 rule judged on the claim amount at decision time? Do earlier approvals reset if the claim is rejected, resubmitted or a setting changes? If the only treasurer submits a claim, is it acceptable that it waits until a second treasurer is added?

**A.** Yes. Over £100.00 it stays `submitted` after the first approval, and the same treasurer approving again changes nothing. It becomes `approved`, and the member gets the mail, only after a second, different treasurer approves. That's the bank mandate: two signatures over £100. The limit is checked when each approval is given, against the `second_approval_over` setting as it is then. If a claim is rejected and sent again, earlier approvals don't carry over. Whether a setting change resets approvals I haven't thought about. Your call. If the only treasurer sends in a claim, yes, it waits for another treasurer, and over £100 both approvals must come from other treasurers.

**Q41.** Must a claim be fully approved (both approvals where two are needed) before it can be marked paid, never straight from 'submitted'? May a treasurer reject or pay their own claim, with only approval barred, or must another treasurer make every decision on it? May an approved claim be rejected by a different treasurer than the one who approved it?

**A.** Whether a claim can go straight from submitted to paid I haven't thought about. Your call. The same goes for a treasurer rejecting or paying their own claim, and for whether a different treasurer may reject an approved one. The one firm rule is that nobody approves their own claim.

**Q42.** How are the settings (receipt_from, second_approval_over, claim_window_days, largest_claim, mileage_rate, and the 10-day overdue period) read and changed: which endpoint (e.g. GET/PUT /settings), treasurers only, can the examiner read them, what are the defaults (£10.00, £100.00, 60 days, £500.00, and mileage_rate), should nonsense values such as negative amounts be refused, and should changes be logged with who and when? Does a changed setting apply only to decisions and submissions made from then on, leaving already-recorded approvals alone?

**A.** `GET /settings` gives them all as one object and `PUT /settings` takes any of them. Only treasurers can change them; the examiner can read them. The defaults are `receipt_from` "10.00", `second_approval_over` "100.00", `claim_window_days` 60, `largest_claim` "500.00" and `mileage_rate` "0.45". Money is written as strings and the day count as a whole number. A value that makes no sense is refused and nothing changes. A change applies at once, is kept, and is judged at the moment of each decision. The 10-day overdue period as a setting, and logging who changed what, I haven't thought about. Your call.

**Q43.** What is mileage_rate for? Can a member claim mileage by sending miles instead of an amount, with the service computing the amount as miles × rate? If so, what unit is the rate (pence or pounds per mile), what is its default, and how is it submitted? Or is it only a stored setting for now?

**A.** Yes, it's for mileage. A member sends `miles`, a whole number, in place of `amount`, and the service works out the amount at the `mileage_rate`. That rate is in pounds per mile and defaults to "0.45", the tax office's rate, so nobody argues about it. A claim with both miles and an amount is refused.

**Q44.** How do the roles work? Can a person be both examiner and treasurer? Can any treasurer create, promote or demote treasurers and examiners (e.g. via POST /members and PATCH /members/{id}), including demoting themselves, as long as the last treasurer is never removed or demoted? Can examiners and treasurers submit claims? What session length applies to the examiner (30 days like members or 8 hours like treasurers)? Do examiners log in with the same login link as everyone else?

**A.** The examiner is added with `"examiner": true`. They can read every claim and change nothing, and they are not a treasurer. Treasurers can send in their own claims, but another treasurer approves them. The last treasurer can never be removed. The rest I haven't thought about: being both roles, who promotes or demotes, demoting the last treasurer, examiners claiming, the examiner's session length and how they log in. Your call.

**Q45.** When a rejected claim is resubmitted, which fields may the member change (amount, description, spent_on, receipt, category)? Are the 60-day window, £500 cap, receipt rule and duplicate check applied again, and is the window measured from the original spend date or the resubmission date? Does the claim go back to 'submitted' with a fresh position in the oldest-first order, and does the old rejection reason stay visible in the history?

**A.** With `POST /claims/{id}/resubmit` the member may change `amount`, `description`, `spent_on`, `receipt`, `category` or `miles`, and what isn't sent stays as it was. The claim goes back to `submitted` with the same number, and earlier approvals don't carry over. The 60 days aren't counted again, and sending a rejected claim again doesn't count as a duplicate of itself. Re-checking the cap and receipt rule, its place in the order, and keeping the old reason in the history I haven't thought about. Your call.

**Q46.** Who may see member details? Should there be a GET /members list (my suggestion: treasurers and the examiner only), can the examiner see members' names and emails, and can ordinary members see only their own details? Which fields should GET /claims return to the examiner and treasurers beyond the member's own (e.g. member name and email)? May the examiner download the CSV export and see claim history?

**A.** Who sees member details, a `GET /members` list, and which member fields appear on claims I haven't thought about. Your call. The examiner can download `GET /export/claims.csv`, and since they read every claim, they see its history too.

**Q47.** When a member is removed, should their sessions and unused login links stop working immediately? If the same email is added again later, should it be the same member id reinstated with their old claims (my suggestion) or a new member? Should emails be compared case-insensitively, with duplicates refused with a 409 when adding a member?

**A.** A removed member can't log in or send new claims. Beyond that, ending their sessions and links at once, re-adding the same email, and case-insensitive duplicates I haven't thought about. Your call.

**Q48.** What are the exact columns, in order, for GET /export/claims.csv (the spreadsheet's columns), and what format goes in each: amount in pounds with two decimals, ISO dates, status, reference, paid_on?

**A.** Exactly `number,member,category,spent_on,amount,status,paid_on,reference`, in that order, one row per claim, oldest first. `member` is the member's name, and `paid_on` and `reference` are empty until the claim is paid. Amounts are as the service shows them, like 12.50. Date format I haven't thought about. Your call.

**Q49.** For the 18:00 UK time digest: should it follow local time (GMT/BST, so 17:00 UTC in summer)? Does it list only claims still needing a decision (including those awaiting a second approver) or also approved-but-unpaid ones? Should a treasurer's own claims appear in their digest? Should the examiner get no digest or overdue mail? Does the 10-day overdue count run from final approval (the second approval for large claims)? If the server was down or the clock jumped past 18:00, should the missed digest and overdue mails go out when it next runs (one digest, not one per day) or be skipped?

**A.** Yes, 18:00 on the UK clock, summer and winter. It lists claims waiting for a decision, including one over £100.00 with only one approval. The digest and overdue mails go to treasurers, and the examiner isn't one. The 10 overdue days run from the approval that made the claim `approved`, so the second one for big claims. Whether to list approved-but-unpaid claims, a treasurer's own claims, and catching up on missed digests I haven't thought about. Your call.

**Q50.** If a claim names a category that is not in categories.txt, should it be refused with a field error or treated as 'other'? Should categories.txt be re-read on each request so edits apply without a restart? What is the field name for the category on a claim?

**A.** Refused, with `field` set to `category`. A claim with no category at all is `other`. The file is read when the server starts, so an edit needs a restart. The field is `category`.

**Q51.** Should the history entries have a fixed shape, e.g. {at, by (member_id), action, note}, with actions such as submitted, approved, rejected, resubmitted, withdrawn, paid, so the screens can rely on it?

**A.** Yes. Call it `history`, a list of `{"at", "by", "what"}`. `at` is an ISO 8601 time and `by` is a member id. `what` is one of `submitted`, `first approval`, `approved`, `rejected`, `paid`, `withdrawn` or `resubmitted`. A note field I haven't thought about.

**Q52.** What validation limits apply? Is a blank or whitespace receipt refused when one is required (£10.00 or more, including exactly £10.00), and what are the length limits for receipt text, rejection reason and payment reference (my suggestions: 140 for receipt like the description, 500 for the reason; and is a blank or very long reference refused)? Should the duplicate check ignore capitalisation and extra spaces and also match already-paid claims? Is 'today' for the 60-day rule and paid_on the UK date or the UTC date, and may paid_on be in the future or before the spend date? Is a 16 KB request body limit acceptable, with larger bodies refused with 413?

**A.** £10.00 exactly needs a receipt. A blank receipt, and length limits on receipt, reason and reference, I haven't thought about. The duplicate check ignores capitals and spaces at the ends. It does match paid claims, since only rejected or withdrawn ones are left out. The 60 days are counted in UK dates. Which date `paid_on` defaults to, and whether it may be in the future or before the spend date, I haven't thought about. The body size limit is up to you.

**Q53.** Should members get any email beyond approved, rejected and paid (e.g. a welcome mail with a login link when added, or a confirmation on submitting or withdrawing)? Should the approved and paid mails include the amount and description as well as the reference?

**A.** Mails beyond approved, rejected and paid I haven't thought about. Your call. The subject of each of those mails has the claim's number and the amount written like `£37.25`, and the `paid` mail carries the reference. "Your claim was approved" three times over tells nobody anything.

**Q54.** Operational points: may login requests be rate-limited (e.g. 5 per hour per email, answered with 429)? Should login tokens and session ids be stored only as hashes, and DATA_DIR files be readable only by the server's user? Should the login link base URL be configurable via a BASE_URL environment variable defaulting to https://garden.example? Is it fine to keep claims, audit history and outbox files forever with no deletion or archiving, given about 80 members?

**A.** Rate limits, hashing and file permissions, a `BASE_URL`, and how long to keep things I haven't thought about. Your call.
