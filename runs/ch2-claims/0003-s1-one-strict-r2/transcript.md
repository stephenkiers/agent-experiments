# Questions put to the client, and the client's answers

**Q1.** Can there be more than one treasurer, and may a treasurer approve, reject or mark as paid their own claim, or must someone else do it?

**A.** Yes, there are two or three of us. A treasurer can't approve their own claim; another treasurer has to, because I buy more than anyone and it mustn't look as if I pay myself. I haven't thought about rejecting or marking paid your own claim. Your call.

**Q2.** Who should see claims: should ordinary members see only their own, with treasurers seeing all?

**A.** Yes. A member sees only their own claims and treasurers see all of them. What people spend, and what they get turned down for, is their own business.

**Q3.** Do members need to attach a receipt (photo or file) to a claim, or is the description enough, with receipts handled outside the system?

**A.** No photos or files; the service doesn't hold pictures. A claim of £10.00 or more has to say where its receipt is in a short bit of text, like "paper, in the green tin". Call the field `receipt`, with the limit as the setting `receipt_from`. Under ten pounds no receipt is needed, because nobody keeps the receipt for a ball of twine.

**Q4.** Is there a deadline for claiming, such as within a set number of days of the spending date, and what should happen to late claims?

**A.** Yes, 60 days from the day the money was spent. Anything later is refused, and so is a spend date in the future, because claims from last summer turn up after the accounts are closed. Make it the setting `claim_window_days`.

**Q5.** Is there a spending limit or a threshold above which a claim needs extra approval, such as a second person or committee sign-off?

**A.** A claim over £100.00 needs two different treasurers to approve it, the same as the bank mandate's two signatures. After the first approval it's still `submitted`, and the member hears nothing until the second. £100.00 exactly needs only one. The limit is the setting `second_approval_over`.

**Q6.** Should anything happen automatically at a set time, such as reminding treasurers about claims left waiting or escalating or expiring them? If so, after how long and who gets the email?

**A.** Each treasurer gets one mail a day at 18:00 UK time listing the claims still waiting, of kind `digest`, and none on a day with nothing waiting. That's when we sit down to it anyway. Ask me about specifics.

**Q7.** Should treasurers be emailed when a new claim is submitted, and if so, immediately for each claim or as a periodic summary (how often)?

**A.** No mail per claim. After the plant sale twenty come in an hour. Each treasurer gets one `digest` mail a day at 18:00 UK time listing what's waiting, and nothing on a day when nothing is.

**Q8.** Can a member edit or withdraw a claim after sending it, and if so, up to what point?

**A.** A member can withdraw their own claim while it's still `submitted`, with `POST /claims/{id}/withdraw`. After that it shows as `withdrawn` and nothing more can happen to it. It saves the treasurer a rejection. I haven't thought about editing a sent claim. Your call.

**Q9.** Can a rejected claim be corrected and resubmitted, or does the member send a new one?

**A.** The member corrects it and sends it again, and it keeps its number. Most rejections are a wrong amount or a missing receipt, and one number per purchase keeps the books readable. Call it `POST /claims/{id}/resubmit`.

**Q10.** Can a treasurer undo an approval or rejection, or a mistaken 'paid' mark?

**A.** An approved claim can still be rejected, with a reason, right up until it's paid, because mistaken approvals happen. A paid claim is final. Once the money's left, the service can't get it back, so it shouldn't pretend to. I haven't thought about undoing a rejection. Your call.

**Q11.** When a member leaves (is removed), what should happen to their unpaid claims: still payable, cancelled, or should removal be blocked until they are settled?

**A.** Their claims stay, and they can still be approved and paid. The mails still go to their old address. They left the group, but the group still owes them the money.

**Q12.** How do you actually pay people (bank transfer, cash), and does the system need to store bank details or a payment reference or date?

**A.** By bank transfer. Don't store bank details. When a treasurer marks a claim paid with `POST /claims/{id}/paid`, they must give the bank `reference`, and may give `paid_on`, which is today if left out. Without the reference nobody can match a claim to the bank statement.

**Q13.** Should the system detect likely duplicate claims (same member, amount and date), and if so, refuse them or just flag them to the treasurer?

**A.** Refuse it, if it's the same member, amount, spend date and description while the first isn't rejected or withdrawn. Paying twice is the mistake that's hard to undo. Answer 409, with `duplicate_of` naming the first claim.

**Q14.** Do you have budget categories or projects that claims should be assigned to?

**A.** Yes. Each claim has a `category` from a list kept in a plain text file, `categories.txt`, one per line, that a treasurer can edit, because the committee adds one most years. A claim with none is `other`, and one not on the list is refused.

**Q15.** Do you need any reports or exports, such as totals for a year or a CSV for your accounts or AGM?

**A.** A CSV of every claim with exactly my spreadsheet's columns, `number,member,category,spent_on,amount,status,paid_on,reference`, at `GET /export/claims.csv`, for treasurers and the examiner only. The books stay in the spreadsheet. And `GET /summary` giving `waiting`, `owed` and `paid` totals to the penny, since it's the first thing asked at every committee meeting.

**Q16.** Do you need a history of who did what and when on each claim (for audit), visible to whom?

**A.** Yes. Each claim carries its `history`, every step with when, who and what, because the examiner asks that every year.

**Q17.** Is there a yearly or per-member cap on how much can be claimed?

**A.** No yearly or per-member cap. There is a limit on a single claim: £500.00, and anything bigger is refused, because that goes to a committee vote and is paid by invoice. It's the setting `largest_claim`.

**Q18.** How long should an emailed login link stay valid, and how long should someone stay logged in before needing a new link?

**A.** A login link works for 30 minutes and once only. This is about money. A treasurer stays logged in for 8 hours, because of the shared laptop in the hall. A member stays logged in for 30 days on their own phone, and `POST /logout` ends a session at once.

**Q19.** How long must records of claims and former members be kept, and is there any point when they should be deleted?

**A.** I haven't thought about that. Your call.

**Q20.** Is rejecting a claim without a reason acceptable, or must a reason always be given and included in the email to the member?

**A.** A reason must always be given, and the `rejected` mail carries it word for word. A bare "rejected" just makes the member phone; the reason is what lets them fix it.

**Q21.** How are the examiner's accounts set up: does a treasurer add them like a member with a flag such as `examiner: true`, and besides downloading the CSV, should they be able to read all claims and their histories (but change nothing)?

**A.** Yes. A treasurer adds them like any member, with `"examiner": true` on `POST /members`. They can read every claim but change nothing. The accounts are examined once a year, and today that means printing everything.

**Q22.** Where should the settings (`receipt_from`, `claim_window_days`, `second_approval_over`, `largest_claim`) live and be changed: for example a `settings.json` file in `DATA_DIR` that you edit by hand, or something else?

**A.** Not a file I edit by hand. A treasurer changes them without a developer through `GET /settings` and `PUT /settings`, and a change applies at once and is kept. The settings are `receipt_from`, `second_approval_over`, `claim_window_days`, `largest_claim` and `mileage_rate`. The committee votes on these at the annual meeting.

**Q23.** Where should `categories.txt` live, is editing the file by hand on the server enough for a treasurer (no screen or endpoint needed), and which categories should it start with?

**A.** `categories.txt` goes beside `server.py`, one category per line, and a treasurer editing it by hand is enough. Start it with seeds and plants, tools, hall hire, refreshments, printing, travel, other. The committee adds one most years.

**Q24.** When a rejected claim is resubmitted after the 60 days have passed, should it be accepted as long as it was first sent in time (and its spend date isn't changed), or refused?

**A.** Accept it. The 60 days are not counted again when a rejected claim is sent back. Most rejections are a wrong amount or a missing receipt, and that shouldn't cost the member their money.

**Q25.** A claim over £100 from one of you needs two other treasurers, so if there are only two of you it can't be approved: should it simply wait until there is a third, or should some other rule apply?

**A.** Both approvals have to come from treasurers other than the one who claimed. It mustn't look as if I pay myself. Beyond that, I haven't thought about it. Your call.

**Q26.** In `GET /summary`, are `waiting` = submitted, `owed` = approved but not paid, and `paid` = everything ever paid (rather than just this year), or do you mean something different?

**A.** `waiting` and `owed` are as you say, but `paid` is only this year, and that means the group's year, 1 April to 31 March. That's the year in our constitution.

**Q27.** Who may see `GET /summary`: treasurers only, treasurers and the examiner, or every member?

**A.** Treasurers and the examiner only. Members see their own claims and nothing more.

**Q28.** Should the 18:00 digest list only claims still `submitted`, or also approved claims that haven't been paid yet?

**A.** Only claims still waiting for approval, which means `submitted`. That includes a claim over £100 that has had its first approval but not its second.

**Q29.** In the CSV, should `member` be the person's name or email address, and is `number` a simple running number (1, 2, 3…) that is also the claim's id?

**A.** `member` is the person's name, because that's what's in my spreadsheet. The number isn't a plain running number. It's the year and a count, like `2027-001`, starting again each calendar year and never reused, and it is the claim's `id`. That matches the paper forms in my folder.
