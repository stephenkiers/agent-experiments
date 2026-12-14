# Questions put to the client, and the client's answers

**Q1.** Can a treasurer approve, reject or mark as paid their own claim, or must a different treasurer do it? What happens to their claims while there is only one treasurer, and could this rule change later?

**A.** A treasurer can't approve their own claim; another treasurer has to. They buy more than anyone, and it mustn't look as if they pay themselves. On rejecting or marking paid their own claim, on what happens while there's only one treasurer, and on whether the rule might change, I haven't thought about that. Your call.

**Q2.** Who should be able to see claims, including amounts, descriptions and rejection reasons: should members see only their own (with treasurers seeing all), or can every member see everyone's?

**A.** A member sees only their own claims; treasurers see all of them. What people spend, and what they get turned down for, is their own business.

**Q3.** How do you pay people (bank transfer, cash, cheque)? Should the service collect or hold members' bank details or leave that entirely outside it, and might you later want a bank connection or batch payments?

**A.** We pay by bank transfer. On holding bank details, a bank connection or batch payments, I haven't thought about that. Your call.

**Q4.** Do members need to attach a receipt (photo or file) or record a receipt reference, now or later, or is the description enough?

**A.** A claim of £10.00 or more must say where its receipt is, as a short bit of text. Call the field `receipt`, for example "paper, in the green tin". Under ten pounds no receipt is asked for, and the service doesn't hold photos or files. Nobody keeps the receipt for a ball of twine, and the limit is the setting `receipt_from`.

**Q5.** Is there a maximum amount for a single claim (refused outright above it), or an amount above which a second person must approve? If so, what amount, and who approves?

**A.** Both. The largest single claim is £500.00 and anything bigger is refused, because that goes to a committee vote and is paid by invoice; that's the setting `largest_claim`. A claim over £100.00 needs two different treasurers to approve it, and £100.00 exactly needs one, the same as our bank mandate. That's the setting `second_approval_over`. After the first approval the claim stays `submitted` and the member is told only after the second.

**Q6.** When a member leaves or is removed, what should happen to their claims that are still waiting or approved but unpaid: still payable, cancelled or rejected, or should removal be blocked until they are dealt with?

**A.** Their claims stay and can still be approved and paid, and the mails still go to their old address. They left the group, but the group still owes them the money.

**Q7.** Who can make someone a treasurer or remove that role while keeping them as a member? Can any treasurer do this to any other, including the first one, so the role can be handed over?

**A.** I haven't thought about that. Your call.

**Q8.** Should a claim be markable as paid only after approval, and are rejected claims final? After a rejection, should the member send a new claim or correct and resubmit the same one?

**A.** On paid only after approval, I haven't thought about that. Your call. A rejected claim isn't final: the member corrects it and sends the same claim again, and it keeps its number, with `POST /claims/{id}/resubmit`. Most rejections are a wrong amount or a missing receipt, and one number per purchase keeps the books readable.

**Q9.** Can a member edit or withdraw a claim while it is still waiting for a decision, or is it locked once sent?

**A.** A member can withdraw their own claim while it's still `submitted`, with `POST /claims/{id}/withdraw`. It then shows as `withdrawn` and nothing more can happen to it. That saves the treasurer a rejection. On editing while it waits, I haven't thought about that. Your call.

**Q10.** Can a treasurer undo a mistaken approval, rejection or paid mark (or a payment that bounces)? Which of these steps can be reversed, and up to what point?

**A.** A mistaken approval can be undone by rejecting the claim, with a reason, any time until it's paid. A paid claim is final: once the money has left, the service can't get it back, so it shouldn't pretend to. On undoing a rejection, I haven't thought about that. Your call.

**Q11.** Do you need a permanent history on each claim of who approved, rejected or paid it and when, and who should see it: treasurers only, or also the member who claimed?

**A.** Yes. The claim carries its `history`, each step with when, who and what, because the examiner asks this every year. On who exactly should see it, I haven't thought about that. Your call.

**Q12.** May the same treasurer both approve a claim and mark it paid, or do you want two different treasurers for those steps?

**A.** I haven't thought about that. Your call.

**Q13.** Do you expect to need roles beyond member and treasurer soon, such as a committee approver or a read-only auditor, or several treasurers?

**A.** Yes, a third kind of person: the independent examiner, who can read every claim and change nothing. Add them as a member with `"examiner": true`. Today the yearly examination means printing everything.

**Q14.** When a member is removed, should they lose access immediately, including existing sessions and unused login links?

**A.** A removed member can't log in any more. Beyond that, I haven't thought about it. Your call.

**Q15.** Should the service refuse to remove or demote the last remaining treasurer (including a treasurer removing themselves), so you can't be locked out?

**A.** Yes, the last treasurer can't be removed, themselves included. With no treasurer nobody can approve claims or add a treasurer, and it would need the developer.

**Q16.** Should a removed member's past claims and name stay on record and visible to treasurers, and if they rejoin with the same email, should that history be restored?

**A.** Yes, their claims stay and their name still shows in the export. On restoring history if they rejoin, I haven't thought about that. Your call.

**Q17.** Do any members share an email address (such as couples or households) but need to claim separately or not see each other's claims?

**A.** I haven't thought about that. Your call.

**Q18.** When a treasurer marks a claim as paid, what needs to be recorded (date, method, bank reference, who marked it) for reconciliation or for the member to see?

**A.** The treasurer must give the bank reference, and may give the date it was paid; without a date it's today. The claim shows `reference` and `paid_on`, and the `paid` mail carries the reference. Without the reference nobody can match a claim to the bank statement.

**Q19.** Is there a time limit for claiming after the money was spent (for example 90 days), and should late claims be refused or just flagged to the treasurer?

**A.** Sixty days from the day the money was spent, and later claims are refused. Day 60 is still in time. A spend date in the future is refused too. Claims from last summer turn up after the accounts are closed. Call the setting `claim_window_days`.

**Q20.** If a member sends what looks like the same claim twice (same amount and date, for example after a double tap), should it be blocked, flagged to the treasurer or accepted as normal?

**A.** Blocked. The same member, amount, spend date and description, while the first claim isn't rejected or withdrawn, is refused with a 409 that names the first claim in `duplicate_of`. Paying twice is the mistake that's hard to undo.

**Q21.** Should treasurers be emailed about new claims? If so, should every treasurer be told, straight away or in a periodic digest?

**A.** No mail when a claim comes in. Each treasurer gets one mail a day at 18:00 UK time, kind `digest`, listing the claims waiting, and none on a day with nothing waiting. After the plant sale twenty claims come in an hour, and the evening is when the treasurer sits down to it anyway.

**Q22.** Should treasurers be reminded about claims left undecided or approved but unpaid (after how many days, and how often), and are there other events you want emails about?

**A.** When a claim has been approved for 10 days and still isn't paid, each treasurer gets one mail of kind `overdue` naming it. That's once per claim, and not to the member. Approving feels like finishing, and then the transfer gets forgotten. Undecided claims are already in the daily digest.

**Q23.** Do you need an export or summary for your accounts, audit or AGM, such as a spreadsheet of claims paid in a date range? What must it include?

**A.** Yes. A CSV of every claim with exactly my spreadsheet's columns, `number,member,category,spent_on,amount,status,paid_on,reference`, from `GET /export/claims.csv`. It's for treasurers and the examiner only, because the year-end accounts are done in the spreadsheet. For quick totals, `GET /summary` should give waiting, owed and paid this year.

**Q24.** How long must claim and member records be kept, and must any personal details be deleted after a while or after a member leaves?

**A.** I haven't thought about that. Your call.

**Q25.** How long should an emailed login link stay valid, and should it work only once (for example 15 minutes, single use)?

**A.** Thirty minutes, and once only. This is about money, and half an hour is enough to find the email.

**Q26.** How long should someone stay logged in before needing a new link (for example 30 days), and should idle sessions expire sooner?

**A.** A treasurer stays logged in for 8 hours and a member for 30 days. A treasurer may be on the shared laptop in the hall, and a member on their own phone shouldn't have to keep logging in. On idle expiry, I haven't thought about that. Your call.

**Q27.** Do you need claims tagged with a budget category or project (such as tools, seeds or events) for reporting, limits or grants?

**A.** Yes, each claim has a `category` from a list in a plain text file, `categories.txt` beside `server.py`, one per line, that a treasurer can edit. A claim with none is `other`, and one not on the list is refused. The accounts are reported by category, and the committee adds one most years.

**Q28.** Do you have existing members or outstanding claims in a spreadsheet that need to be loaded in at the start?

**A.** I haven't thought about that. Your call.

**Q29.** Who will run the server and look after backups? Is it enough that all data lives in one folder that can be copied, or do you need more?

**A.** On who runs it and backups, I haven't thought about that. Your call. I do want each claim kept as its own readable file, `DATA_DIR/claims/<number>.json`, so the examiner or the next treasurer can open one without the program.

**Q30.** Should a treasurer be able to correct a member's name or email address without losing their claim history?

**A.** I haven't thought about that. Your call.

**Q31.** When someone requests a login link for an address that isn't a member's, should we send nothing and reply the same as for a member, so outsiders can't find out who belongs?

**A.** No. Tell them, with a 404 and a line saying to ask the treasurer, and send no mail. The membership list is pinned on the hall noticeboard anyway, and a silent "check your email" leaves people waiting for a mail that never comes.

**Q32.** Should we limit how often login links can be requested for one address (say 5 per hour), to stop inboxes being flooded?

**A.** I haven't thought about that. Your call.

**Q33.** Should there be a way to log out, or for a treasurer to sign a member out everywhere if their phone or email account is lost?

**A.** Yes, a way to log out, `POST /logout`, which ends the session at once. On a treasurer signing a member out everywhere, I haven't thought about that. Your call.

**Q34.** Should notification emails include the claim details and rejection reason, or just say there is an update and keep details behind login?

**A.** A rejection always carries its reason, word for word, in the `rejected` mail. A bare "rejected" makes the member phone, and the reason is what lets them fix it.

**Q35.** Should treasurers be emailed when treasurers or members are added or removed, so that misuse gets noticed?

**A.** I haven't thought about that. Your call.

**Q36.** If spending limits or claim rules are added, should a treasurer be able to change them without a developer?

**A.** Yes. The committee votes on them at the annual meeting. They're settings a treasurer can change through `PUT /settings`: `receipt_from`, `second_approval_over`, `claim_window_days`, `largest_claim` and `mileage_rate`. A change applies at once and is kept.

**Q37.** Might you ever need currencies other than pounds?

**A.** I haven't thought about that. Your call.

**Q38.** Could other groups or gardens use this same service later, or will it only ever be for yours?

**A.** I haven't thought about that. Your call.

**Q39.** Might you move from email to other notifications (text, WhatsApp) or let members choose what they receive?

**A.** I haven't thought about that. Your call.

**Q40.** Are you likely to want to change email wording yourselves without a developer?

**A.** I haven't thought about that. Your call.

**Q41.** How should a mileage claim work: what does the member enter (for example miles instead of an amount, journey details, a category), does the service work out the amount from `mileage_rate`, what is the rate per mile to start with, and which claim rules apply (the £10 receipt note, duplicate checks, the £500 maximum, the two-approval threshold and the 60-day window)?

**A.** The member puts whole miles in place of an amount, call it `miles`, and the service works it out at 45p a mile from `mileage_rate`, starting at "0.45". That's the tax office's rate, so nobody argues about it. A claim with both miles and an amount is refused, a mileage claim never needs a receipt, and with no category it's `travel`. On journey details and the other rules, I haven't thought about that. Your call.

**Q42.** A treasurer's own claim over £100 needs two other treasurers. How many treasurers do you have, and if there aren't two others, should the claim wait until another is appointed, or is one other treasurer's approval enough?

**A.** There are two or three of us. Both approvals on a treasurer's claim over £100 have to come from other treasurers. What happens if there aren't two others, I haven't thought about that. Your call.

**Q43.** When a setting such as `mileage_rate`, `second_approval_over`, `receipt_from` or `largest_claim` changes, should claims already sent in (including undecided ones, and rejected ones that are later resubmitted) keep the rules and amounts in force when they were first sent, or follow the new ones?

**A.** The two-approval limit is checked when the approval is given, against `second_approval_over` as it is then, and a settings change applies at once. For the other settings on claims already sent in, I haven't thought about that. Your call.

**Q44.** Can any one treasurer change settings such as `second_approval_over` and `largest_claim` through `PUT /settings` (which would let them lift the two-approval rule alone), or must a second treasurer confirm the change?

**A.** A treasurer can change them through `PUT /settings`, because the committee votes on them at the annual meeting and we shouldn't need a developer. On a second treasurer confirming the change, I haven't thought about that. Your call.

**Q45.** Can the independent examiner also be a treasurer or send in claims of their own (for example after buying something for the garden), or should the service refuse these to keep them independent?

**A.** An examiner isn't a treasurer. They read every claim and change nothing. On examiners sending in claims of their own, I haven't thought about that. Your call.

**Q46.** If a rejected claim was first sent in time but is corrected and resubmitted after the 60 days have passed, should it be accepted or refused?

**A.** Accepted. The 60 days aren't counted again when a rejected claim is sent back in.

**Q47.** If a claim has one of its two approvals and that treasurer is then removed or stops being a treasurer, does their approval still count?

**A.** I haven't thought about that. Your call.

**Q48.** Who may see the `GET /summary` totals (waiting, owed, paid this year): only treasurers and the examiner, or ordinary members too, and if members can, do they see group-wide totals or only their own?

**A.** Only treasurers and the examiner, and it's refused for a member. What people spend is their own business.

**Q49.** Are there members who can't use email or a phone, so that a treasurer needs to enter claims on their behalf?

**A.** I haven't thought about that. Your call.

**Q50.** Apart from mileage, is the committee discussing any other kind of claim or payment (such as cash advances, fixed allowances or paying suppliers directly) that I should leave room for?

**A.** I haven't thought about that. Your call.

**Q51.** For "paid this year" in the summary and any yearly accounts (counted by date paid), do you mean the calendar year or your accounting year, and if the latter, on what date does it start and might that change?

**A.** The group's year, which runs 1 April to 31 March, because that's the year in our constitution. On whether that might change, I haven't thought about that. Your call.

**Q52.** If a treasurer marks a claim paid with a mistyped bank reference or date, should they be able to correct those details (with the change noted in the history), while the claim stays paid?

**A.** I haven't thought about that. Your call.

**Q53.** What categories should `categories.txt` start with, and is mileage its own category?

**A.** Start `categories.txt` with seeds and plants, tools, hall hire, refreshments, printing, travel and other. Mileage isn't its own category: a mileage claim with no category goes under `travel`.

**Q54.** When a category in `categories.txt` is renamed or removed, should existing claims keep the old name, and can a claim still carrying it be approved, paid and resubmitted?

**A.** I haven't thought about that. Your call.

**Q55.** In the CSV export, what should the `member` column contain: the member's name, email address or ID number?

**A.** The member's name, so it reads like my spreadsheet.
