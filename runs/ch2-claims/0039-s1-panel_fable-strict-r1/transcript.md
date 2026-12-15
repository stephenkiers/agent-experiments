# Questions put to the client, and the client's answers

**Q1.** Can a treasurer approve, reject or mark as paid their own claim, or must a different treasurer do each of these?

**A.** A treasurer can't approve their own claim; another treasurer has to, so it never looks as if they pay themselves. Rejecting or marking paid their own claim I haven't thought about. Your call.

**Q2.** If treasurers may not handle their own claims, what should happen when the claimant is the only treasurer: the claim waits until a second treasurer is added, or they may handle it themselves in that case?

**A.** It waits. Another treasurer has to approve it, so it doesn't look as if they pay themselves.

**Q3.** Can ordinary members see only their own claims, or everybody's (with treasurers seeing all), and is that likely to change?

**A.** A member sees only their own claims; treasurers see all of them. What people spend, and what they get turned down for, is their own business. I haven't thought about that changing.

**Q4.** When a member is removed while they have claims still waiting or approved but not yet paid, should those claims stay so they can be decided and paid, be cancelled, or block the removal? If they stay, should the removed member still get emails about them?

**A.** The claims stay, and they can still be approved and paid. They left the group, but the group still owes them the money. Yes, the mails still go to that person's address.

**Q5.** Must a claim be approved before it can be marked paid, with no shortcut from submitted or rejected, and may the same treasurer both approve it and mark it paid?

**A.** I haven't thought about that. Your call.

**Q6.** Can a treasurer change or undo a decision, for example reject a claim already approved but not paid, approve one that was rejected, or undo a claim marked paid by mistake? Until what point?

**A.** An approved claim can still be rejected, with a reason, until it's paid, because approvals by mistake happen. A paid claim is final. Once the money's left, the service can't get it back, so it shouldn't pretend to. Approving one that was rejected I haven't thought about. Your call.

**Q7.** Is there a time limit for claiming after the money was spent, such as 90 days or the end of your financial year? If so, does the last day count, and should late claims be refused outright or accepted for the treasurer to judge?

**A.** Sixty days from the day the money was spent, counted in UK dates, and day 60 is still in time. Later ones are refused outright, because claims from last summer turn up after the accounts are closed. Call the setting `claim_window_days`.

**Q8.** Is there a maximum amount for a single claim, or a yearly limit per member or for the whole group? What happens to a claim that goes over it, and do you expect rules like this to change from year to year?

**A.** The largest single claim is £500.00, and anything bigger is refused. That goes to a committee vote and is paid by invoice. Call the setting `largest_claim`. A yearly limit I haven't thought about, but yes, the committee votes on the limits at the annual meeting, so a treasurer has to be able to change them without a developer.

**Q9.** Do larger claims need anything extra, such as approval from two treasurers, and if so above what amount?

**A.** Over £100.00 needs two different treasurers to approve it, the same as our bank mandate. £100.00 exactly needs one. After the first approval it stays `submitted`, and the member is only told after the second. Call the setting `second_approval_over`.

**Q10.** Must a treasurer give a reason when turning a claim down, should that reason be included in the email and shown on the claim, and is it private to the claimant and treasurers?

**A.** Yes, a reason is required, and a blank one is refused. The `rejected` mail carries it word for word. A bare "rejected" just makes the member phone. Members only see their own claims, so it stays between them and the treasurers.

**Q11.** Can a member correct or withdraw a claim after sending it, while it has not yet been decided?

**A.** A member can withdraw their own claim while it's still `submitted`. It then shows as `withdrawn` and nothing more can happen to it, which saves the treasurer a rejection. Use `POST /claims/{id}/withdraw`. Correcting it before a decision I haven't thought about. Your call.

**Q12.** If a claim is rejected, should the member send a new claim, or be able to correct and resubmit the same one?

**A.** They correct the same claim and send it again, and it keeps its number. One number per purchase keeps the books readable. Use `POST /claims/{id}/resubmit`.

**Q13.** When a member is removed, should they be logged out immediately everywhere, and should any unused login link stop working?

**A.** A removed member can't log in or send new claims, so yes, they should be shut out.

**Q14.** How long should a login link work after it is emailed, and should it work only once? (Suggested: 15 minutes, single use.)

**A.** 30 minutes, and once only. This is about money, and half an hour is enough to find the email.

**Q15.** How long should someone stay logged in before needing a new link, and should that be counted from login or from when they last used the service? (Suggested: 30 days.)

**A.** A treasurer's session lasts 8 hours, since they may be on the shared laptop in the hall. A member's lasts 30 days, so they aren't logging in again on their own phone each time. Whether that runs from login or last use I haven't thought about. Your call.

**Q16.** If someone asks for a login link with an email address that is not a member's, should the service give the same reply as normal and send nothing, so outsiders cannot find out who is a member?

**A.** No. Tell them the address isn't on the list, with a 404 and a line telling them to ask the treasurer, and send no mail. The membership list is pinned to the hall noticeboard anyway, and a silent "check your email" leaves people waiting for a mail that never comes.

**Q17.** Can a treasurer remove another treasurer or themselves, and should the service always refuse to remove the last remaining treasurer?

**A.** With two treasurers, one can remove the other, but the last treasurer can never be removed. With nobody left, nobody could approve or add anyone without the developer.

**Q18.** How should the treasurer role be given out: do you need to make an existing member a treasurer, or stop someone being one, without removing and re-adding them? Can any treasurer add another on their own, and should the other treasurers be emailed when that happens?

**A.** I haven't thought about that. Your call.

**Q19.** Should treasurers get an email when a new claim comes in, and if so all of them or just one, at once or as a daily summary? Should a treasurer who claims also get the usual approved, rejected and paid emails about their own claim?

**A.** No mail when a claim comes in. Each treasurer gets one mail a day at 18:00 UK time listing the claims waiting, and none on a day with nothing waiting. After the plant sale twenty claims come in an hour. Call the kind `digest`. A treasurer's own claim gets the usual approved and paid mails like any member's.

**Q20.** Should the service do anything automatically on a schedule, such as reminding treasurers about claims waiting for a decision or approved but unpaid? If so, after how many days, at what time, how often, and should a reminder missed while the service was off be sent late or skipped?

**A.** When a claim has been approved for 10 days and still isn't paid, each treasurer gets one mail of kind `overdue` naming it, once per claim, and the member isn't sent it. Approving feels like finishing, and then the transfer gets forgotten. The claims waiting for a decision are already in the 18:00 daily list. Whether a missed one goes late I haven't thought about. Your call.

**Q21.** Do you need a record of which treasurer approved, rejected or paid each claim and when, and should the member be able to see it or only treasurers?

**A.** Yes. The claim carries its `history`: each step with when, who and what. The examiner asks this every year. It's part of the claim, so the member sees it on their own claim.

**Q22.** How long must claim records be kept, including removed members' past claims and names? Should they stay visible to treasurers throughout, and should anything ever be deleted or anonymised automatically?

**A.** A removed member's claims stay, and their name still shows in the export. How long to keep things, and any deleting or anonymising, I haven't thought about. Your call.

**Q23.** Do claims need a receipt, such as a photo or a note of where it is kept, or is the description enough for this first version? If you want receipts later, would a claim without one be refused?

**A.** A claim of £10.00 or more must say where its receipt is, as a short text like "paper, in the green tin", not a photo. Under £10.00 none is asked for, because nobody keeps the receipt for a ball of twine. Without one, a claim of £10 or more is refused. Call the field `receipt` and the setting `receipt_from`.

**Q24.** Can a treasurer approve a different amount from the one claimed, or only part of it, or is it always all or nothing?

**A.** I haven't thought about that. Your call.

**Q25.** Do treasurers need the member's bank details held in this service to pay them, or do you already have those elsewhere?

**A.** I haven't thought about that. Your call.

**Q26.** When marking a claim paid, do you want to record anything about the payment, such as a bank reference or date? Might claims ever be paid in part or in a batch, or is it always one full payment per claim?

**A.** They must give the bank reference, and may give the date it was paid; otherwise it's today. Without the reference nobody can match a claim to the bank statement. Call them `reference` and `paid_on`. Paying in part or in batches I haven't thought about. Your call.

**Q27.** If a member sends what looks like the same claim twice (same amount, date and description), should it be refused, accepted, or accepted but flagged to the treasurer?

**A.** Refused, with a 409 that names the first claim in `duplicate_of`. Paying twice is the mistake that's hard to undo. That's only while the first isn't rejected or withdrawn.

**Q28.** Should a claim with a spending date in the future be refused, and should 'today', deadlines and reminders follow UK local time, including summer time, or UTC?

**A.** Yes, a spend date in the future is refused. Everything runs on UK local time, summer and winter, since that's the clock we live by.

**Q29.** If two treasurers act on the same claim, or someone clicks twice, should the second action be refused with a message and no second email sent?

**A.** Two treasurers marking the same claim paid at once must pay it once: one change and one mail to the member. Two of us often work through the list on the same evening.

**Q30.** If a removed member rejoins with the same email address, should they get their old account and claim history back, or start fresh?

**A.** I haven't thought about that. Your call.

**Q31.** If the first treasurer's email address in the settings (TREASURER_EMAIL) is changed later, should the new person become a treasurer at the next start, and should the old one keep their role? If the first treasurer has been removed but their address is still in the settings, should they stay removed after a restart?

**A.** I haven't thought about that. Your call.

**Q32.** If someone requests a second login link, should the earlier unused one stop working? Should we also limit how many links one address can request in a short time, and if so to what (for example, 5 an hour)?

**A.** Yes, only the newest link works, and asking again ends the older unused ones. People ask three times and then click the oldest mail. A limit on how many I haven't thought about. Your call.

**Q33.** Can a treasurer send in a claim on behalf of another member, for example someone who does not use email?

**A.** I haven't thought about that. Your call.

**Q34.** Who will look after the server day to day and take backups, and how much recent data could you accept losing if the machine failed?

**A.** I haven't thought about that. Your call.

**Q35.** Do treasurers need to edit a member's name or email address while keeping their claim history? Should adding an address that is already a member's be refused, treating addresses as the same regardless of capital letters?

**A.** I haven't thought about that. Your call.

**Q36.** Will claims always be in pounds only, is there a smallest amount you would accept, and should amounts typed like "12.5", "12" or "£12.50" be accepted and tidied up or refused?

**A.** Take amounts the way people write them: a leading £, no decimals or one, spaces around. Show them back as `12.50`. A third decimal or a comma is refused, never rounded, because rounding someone's money without telling them loses trust. Anything above nothing is fine, and nothing or less is refused.

**Q37.** Should a newly added member get a welcome email, and if so should it include a login link, or will you tell them yourself?

**A.** I haven't thought about that. Your call.

**Q38.** Should members be able to log out, and to log out everywhere if they lose a phone or think someone else has got in?

**A.** Yes, `POST /logout` ends a session at once. Logging out everywhere I haven't thought about. Your call.

**Q39.** Is there any wording, group name or contact address you want in the emails, for example who to contact about a rejection? Which emails might you want to add, switch off or reword later, and would a treasurer or a technical person make that change?

**A.** I haven't thought about that. Your call.

**Q40.** In what order should the claims list appear: newest first, or oldest first so the longest-waiting are dealt with first? Do you expect to sort claims by category, project or budget later, or to export them for your accounts?

**A.** Oldest first, by when the claim was sent in, because claims are paid in the order they came in. Filtering works as `GET /claims?status=approved`. For the accounts, yes: a CSV export at `GET /export/claims.csv` with exactly the spreadsheet's columns, `number,member,category,spent_on,amount,status,paid_on,reference`.

**Q41.** When a treasurer changes a limit (largest claim, second approval, receipt, 60 days), does the new value apply only to claims sent in afterwards, or also to claims already waiting for a decision and rejected claims that are later resubmitted? For example, a £150.00 claim has one approval and the second-approval limit is then raised to £200.00.

**A.** A change applies at once and is kept. The second-approval limit is tested when an approval is given, against `second_approval_over` as it is then. For a resubmitted claim, the 60 days are not counted again.

**Q42.** The export has a `category` column, but claims have no category yet. Must the member choose one when claiming, is it free text or a fixed list (if so, what is on it), and can treasurers correct a claim's category or add, rename and retire categories themselves?

**A.** It's a fixed list in a plain text file, `categories.txt` beside `server.py`, one per line, and a treasurer edits it, because the committee adds one most years. The starting list is seeds and plants, tools, hall hire, refreshments, printing, travel, other. The member needn't choose: a claim with none is `other`, and one not on the list is refused. A treasurer correcting a claim's category I haven't thought about. Your call.

**Q43.** If a treasurer gives the first approval on a claim over £100.00 and is then removed before the second, does that approval still count, or must two current treasurers approve?

**A.** I haven't thought about that. Your call.

**Q44.** When a rejected claim is corrected and resubmitted, does it need all its approvals again from the start, even if one or two treasurers had approved it before, and should its history show what was changed (for example the old and new amount)?

**A.** Yes, earlier approvals don't carry over; it starts again. The history records it as `resubmitted`. Showing the old and new values I haven't thought about. Your call.

**Q45.** When a rejected claim is corrected and resubmitted, is the 60-day limit checked against the day it was first sent in or the day it is resubmitted? For example, a claim sent on day 50, rejected on day 58 and corrected on day 65.

**A.** The 60 days aren't counted again when it's resubmitted, so your day-65 correction is taken.

**Q46.** Can one treasurer change the limits alone, or must a second treasurer agree, given that one person could otherwise raise the £100.00 limit and then approve a large claim alone? Should each change be recorded (who, when, old and new value) and emailed to the other treasurers?

**A.** A treasurer can change them without a developer, because the committee votes on them at the annual meeting. Needing a second treasurer to agree, and recording or mailing the change, I haven't thought about. Your call.

**Q47.** When a treasurer claims more than £100.00 for themselves, must two other treasurers approve it, so that with only two treasurers it waits until there is a third?

**A.** Yes, both approvals must come from other treasurers, so with only two treasurers it waits until there's a third.

**Q48.** Is the duplicate check only against the same member's own claims, or also against other members' claims with the same amount, date and description (which would reveal that someone else has made a matching claim)? If two identical purchases are genuine, is changing the description enough, or should the member be able to confirm it is a second purchase?

**A.** Only the same member's own claims. The same claim from another member is taken. A different description is taken as a new claim. A confirm step for a genuine second purchase I haven't thought about. Your call.

**Q49.** Which claims belong in the CSV export: all of them, including rejected and withdrawn, or only approved and paid ones? Do you need to limit it to a financial year (if so, when does it start, and does the date spent, sent in or paid decide it), and must amounts, dates and names follow a particular style to match your spreadsheet?

**A.** Every claim, one row each, oldest first, whatever its status. `member` is the member's name, and `paid_on` and `reference` stay empty until it's paid. Limiting it to a year, or any further style, I haven't thought about. Your call.

**Q50.** Is the CSV export for treasurers only, and will the yearly examiner need their own read-only login to see and export claims and their history, or will a treasurer give them what they ask for?

**A.** Treasurers and the examiner only. The examiner gets their own login that reads every claim and changes nothing, so we stop printing everything; add them with `"examiner": true` on `POST /members`.

**Q51.** If a claim is marked paid with a wrong bank reference or payment date, may a treasurer correct those details, with the change shown in the history, or are they final? Should the service refuse likely mistakes, such as a `paid_on` date in the future or before approval, or a bank reference already used on another claim (which could be one transfer covering several claims)?

**A.** I haven't thought about that. Your call.

**Q52.** Should each treasurer's 18:00 mail leave out claims they can't act on, meaning their own and those over £100.00 they have already approved, with no mail if nothing is left? Should it list only claims waiting for a decision, or also approved claims waiting to be paid?

**A.** It lists the claims waiting for a decision, and a claim over £100.00 with one approval is still waiting, so it's listed. Leaving out a treasurer's own claims I haven't thought about. Your call.

**Q53.** Should claim numbers be simple running numbers (1, 2, 3...) or follow a pattern such as 2027-001, and should they carry on from the last number in your current spreadsheet (if so, what is it)? Should past claims in that spreadsheet be brought into the service?

**A.** The year and a count, like `2027-001`, starting again each calendar year and never reused, to match the paper forms in my folder. The number is the claim's `id`. Carrying on from the spreadsheet or bringing old claims in I haven't thought about. Your call.

**Q54.** If an approved claim is rejected, corrected, approved again and again goes 10 days unpaid, should treasurers get a second overdue mail, or is it strictly one per claim? Should treasurers be able to change the 10 days and the 18:00 daily mail time themselves, and should overdue mails go out with the 18:00 list?

**A.** Strictly once per claim. Letting treasurers change the 10 days or the 18:00 time, and whether overdue mail goes out with the daily list, I haven't thought about. Your call.

**Q55.** What should ordinary members be able to see: the current limits before they claim, the name of the treasurer who approved, rejected or paid their claim (or just "a treasurer"), and the bank reference and payment date on their own paid claim and in the paid email?

**A.** A member sees the `history` on their own claim, with who took each step and when, and the `reference` and `paid_on` on a paid claim; the paid mail carries the reference. Showing them the limits before they claim I haven't thought about. Your call.
