# Questions put to the client, and the client's answers

**Q1.** Who shares a trip's costs by default: everyone with a place when the costs are settled, only those who actually turned up, or a list chosen for each cost? Do people on the waiting list, with an unanswered offer, who dropped out, or organisers who didn't go ever owe anything, and might this rule change later?

**A.** Everyone who actually went on the trip shares the costs. A member's guest counts as one more head, and the member pays that share. People on the waiting list, people holding an unanswered offer and people who dropped out early owe nothing. Someone who drops out inside the late window still pays (`late_dropout_pays`, on by default), and that can be switched off later. An organiser who didn't go doesn't share.

**Q2.** Is every cost split among the same people, or do some apply only to certain people (e.g. the minibus only to those who rode in it, the hut only to those staying overnight, a tea stop only to those who had tea)?

**A.** Every cost is shared by everyone who went. A guest counts as one more head on their host. I don't want costs split differently by who rode or who stayed.

**Q3.** If someone drops out (especially late, after money is committed) or holds a place but doesn't turn up, do they still pay a share or a fixed fee? Where is the cut-off, who decides, and does the organiser need a way to adjust who is sharing?

**A.** Someone who drops out inside the late window still pays their share and their guest's, because the minibus was booked for them. They also keep their place in the sign-up order. The cut-off is the same late window as for sign-ups, and the setting is `late_dropout_pays`, true by default. I haven't thought about no-shows or about organisers adjusting who shares. Your call.

**Q4.** Do organisers, leaders and drivers pay a share like everyone else, or are any of them free or discounted, and could that vary from trip to trip?

**A.** Organisers, leaders and drivers who go pay their share like anyone else who went. I haven't thought about discounts or varying it by trip. Your call.

**Q5.** Should costs always be split equally among those sharing, or do some people pay different amounts, now or soon (e.g. students, juniors, concessions, guests, hardship discounts, or those joining for only part of the trip)?

**A.** Equal shares for now among everyone who went. The club may want weighted shares later, such as half price for juniors, so keep the dividing as a separate part that can be swapped with `COST_SPLITTER`.

**Q6.** Would you prefer everyone to pay one person (an organiser, treasurer or club account) who then reimburses others, or members to pay each other directly in as few payments as possible? Might that change later?

**A.** Members pay each other directly, in as few payments as possible. Clubs argue about the best way, so make that planner swappable with `SETTLEMENT_PLANNER`.

**Q7.** Can the person who paid a cost be someone not going on the trip, such as an organiser who booked the hut, a non-attending driver, any other club member, or someone who dropped out?

**A.** I haven't thought about that. Your call.

**Q8.** Should the service let people record that a repayment has been made, so settled debts drop off what is owed and nobody is asked or chased twice?

**A.** I haven't thought about that. Your call.

**Q9.** Who may mark a repayment as made or received: the person paying, the person owed, an organiser, or any of them?

**A.** I haven't thought about that. Your call.

**Q10.** Should there be a point when a trip's costs are declared final and locked (e.g. when an organiser closes the accounts or people start paying)? Who can close and reopen them, and can costs still be added or corrected afterwards?

**A.** Yes. An organiser settles the accounts, and only once the trip has started. After that, adding, changing and deleting costs are refused with a plain message. An organiser can reopen to correct a mistake and then settle again, and settling twice does nothing new.

**Q11.** If a cost is added, changed or deleted after people have already paid each other back, should the service recalculate and ask for or refund the difference?

**A.** I haven't thought about that. Your call.

**Q12.** Who may edit or delete a cost: any member on the trip, only whoever entered it or paid it (plus organisers), or only organisers?

**A.** A member can change or delete only their own entries. An organiser can change or delete anything. Nobody can put a debt on someone else.

**Q13.** Can any member on the trip record a cost naming someone else as the payer, or may members record only what they paid themselves, with organisers able to record for anyone?

**A.** Members record only what they paid themselves. If `paid_by` is left out it means them, and naming someone else is refused. Organisers can record for anyone.

**Q14.** If a trip is cancelled with money already spent (such as a non-refundable hut deposit), who should share that cost?

**A.** I haven't thought about that. Your call.

**Q15.** Do you need to record deposits, fixed trip fees or other money paid in advance, and count it against what each person owes?

**A.** I haven't thought about that. Your call.

**Q16.** Are costs ever recorded before the trip (such as deposits), while the list of who's going can still change?

**A.** I haven't thought about that. Your call.

**Q17.** Do you need to record money coming back, such as a returned hut deposit or other refund, that reduces what people owe?

**A.** I haven't thought about that. Your call.

**Q18.** Does the club ever pay part of a trip itself (a subsidy, or a cost paid from club funds), or keep any surplus?

**A.** I haven't thought about that. Your call.

**Q19.** Do non-members (guests, partners, children) ever come on trips, and if so who pays their share?

**A.** Yes, members bring guests. The guest isn't in the system, so they count as one more head placed right after their host, and the host pays the guest's share.

**Q20.** What should trigger telling people what they owe and whom to pay: an organiser declaring the costs complete ("settle up"), automatically some time after the trip, or every change?

**A.** The trigger is an organiser settling the accounts after the trip has started. Each person who owes gets one mail with the amount and who to pay. Settling again sends nothing new.

**Q21.** Which money events should send mail (e.g. a cost added, changed or deleted, a final "you owe X to Y" summary, reminders), and to whom? Note that the contract says mail is sent as soon as the event happens.

**A.** The mail that matters is the one sent when an organiser settles. Each person who owes gets it once, with their amount and who to pay. I haven't thought about other money mail. Your call.

**Q22.** When a cost is changed or deleted, especially by someone other than its payer or after people have been told what they owe or have paid, who needs to be told?

**A.** I haven't thought about that. Your call.

**Q23.** Should unpaid people be sent automatic reminders, and if so how long after and how often?

**A.** I haven't thought about that. Your call.

**Q24.** Who should be able to see a trip's costs and settlement: only organisers and those with a place, or also people on the waiting list, holding an offer, or who dropped out or were removed from the trip, particularly if they owe or are owed money?

**A.** Only people who went see the costs, plus organisers, who see everything. Waiting-list people, those with an offer and early drop-outs see nothing. A late drop-out who still pays counts as having gone and sees the costs and their own share.

**Q25.** May members see everyone's shares, balances and payments on a trip, or only their own, with organisers seeing all?

**A.** Only their own share and the payments they're part of, though they can see the costs and the total. Organisers see all. What a person owes is their business.

**Q26.** May mail about costs show other members' names and amounts, or only the recipient's own?

**A.** Only the recipient's own amount and who they're to pay.

**Q27.** How do people actually pay each other (cash, bank transfer)? Should the service show payment or contact details in the settlement or email, and if so whose, to whom, and where would they come from?

**A.** I haven't thought about that. Your call.

**Q28.** If a member is removed from the club while they still owe or are owed money, should removal be blocked, or should their balance and entries stay, visible under their name, and still count in the settlement?

**A.** I haven't thought about that. Your call.

**Q29.** When an amount doesn't divide exactly, is it fine for some people to pay a penny more? Should the spare pennies fall on or avoid anyone in particular (such as the payer), be absorbed by the payer or club, or follow a rounding rule such as to 50p?

**A.** Yes, a penny more is fine. The odd pennies go one each to the first people in sign-up order, and each cost is divided on its own. So 1.00 among three is 34, 33, 33.

**Q30.** Should the service keep a visible history of who added, changed or deleted each cost and when, to help resolve disputes, and who should be able to see it?

**A.** Yes. Every add, change and delete is kept with who, when, and the figures before and after. Only organisers can read it.

**Q31.** Should each trip be settled on its own, or should debts be netted across trips as a running balance?

**A.** I haven't thought about that. Your call.

**Q32.** Is pounds sterling enough, or are trips abroad in other currencies likely?

**A.** Pounds for now, but the sign is a setting, `currency_symbol`, defaulting to £. If the club goes abroad it can be changed without touching the code.

**Q33.** The sign-up service has no way to record a guest yet: who should be able to add or remove a member's guest (the member, an organiser, or both), how many can each member bring, does a guest take one of the trip's places, and until when can guests be changed?

**A.** I haven't thought about that. Your call.

**Q34.** If someone didn't turn up, or was added or missed wrongly, does an organiser need to correct who went before settling, or is the sign-up list always good enough?

**A.** I haven't thought about that. Your call.

**Q35.** If a late drop-out's place (and their guest's) is then taken by someone from the waiting list who goes, does the drop-out still pay a share as well as the replacement?

**A.** Yes, the late drop-out still pays their share and their guest's, because the minibus was booked for them. The person from the waiting list who went pays their share too. That's under `late_dropout_pays`, which is on by default.

**Q36.** Once a trip is settled, should its figures stay exactly as sent until an organiser reopens it, even if a member is later removed or the splitting rule, payment planner or `late_dropout_pays` setting changes?

**A.** I haven't thought about that. Your call.

**Q37.** If an organiser reopens a trip, corrects something and settles again, should people whose amount or payee has changed (including anyone who now owes nothing) get a new mail, with unchanged people getting nothing, or does "settling again sends nothing new" mean no mail at all?

**A.** Settling twice in a row does nothing and sends no new mail. I haven't thought about what should go out after a reopen and a fresh settle. Your call.

**Q38.** If someone who didn't go is owed money (say they booked the hut, then dropped out early), should they see just their own cost, balance and who is paying them, and get a mail saying so, even though early drop-outs otherwise see nothing?

**A.** I haven't thought about that. Your call.

**Q39.** Before an organiser has settled, should members see a provisional figure for what they owe and whom to pay, or only the list of costs and total, so nobody pays too early?

**A.** I haven't thought about that. Your call.

**Q40.** When an organiser records a cost as paid by a member, or corrects a member's entry, may that member still change or delete it, or is it then for organisers only?

**A.** I haven't thought about that. Your call.

**Q41.** If you bring in weighted shares such as half price for juniors, would a member's guest ever need a different weight from their host (for example a child guest), so that guests must be described individually rather than just counted?

**A.** I haven't thought about that. Your call.

**Q42.** If a settlement mail fails to send or someone says they never got it, does an organiser need a way to see that and resend it?

**A.** I haven't thought about that. Your call.

**Q43.** Will you need to record and settle costs for trips that have already happened or been signed up for before this goes live, including any held in an old export or spreadsheet?

**A.** I haven't thought about that. Your call.

**Q44.** Should an organiser be nudged if a trip with costs is still unsettled some days after it happened, and if so after how many days?

**A.** I haven't thought about that. Your call.

**Q45.** For `COST_SPLITTER` and `SETTLEMENT_PLANNER`, do you have a particular way of choosing in mind (environment variable or `config.json`, and what value), or is that my call?

**A.** Environment variables, `COST_SPLITTER` and `SETTLEMENT_PLANNER`, each set to the name of an importable Python module. The splitter module has `split(amount_pence, member_ids)`, which returns pence per head in the same order. The planner has `plan(balances)`, which takes `member_id` and `balance_pence` and returns `from`, `to` and `amount_pence`.
