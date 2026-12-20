# Questions put to the client, and the client's answers

**Q1.** Who shares a trip's costs by default: only people with a confirmed place (split equally), or also no-shows, late dropouts, people on the waiting list or people with an unanswered offer?

**A.** The people who went share it equally, and a member's guest counts as one more head that the member pays for. Someone who drops out inside the late window still shares, for themselves and any guest; that's the `late_dropout_pays` setting, on by default. People on the waiting list or holding an unanswered offer don't share.

**Q2.** If someone drops out, especially after money has been spent or the hut or minibus is booked, do they still owe a share? If so, from what cut-off or on what conditions, and who decides?

**A.** If they drop out inside the late window, yes: they still owe their share and their guest's, because the minibus was booked for them. That's the `late_dropout_pays` setting, on by default. Drop out earlier than that and they owe nothing.

**Q3.** Is every cost split equally among everyone on the trip, or do some apply only to certain people (for example the minibus, hut nights or tea stop)?

**A.** Every cost is shared equally among the people who went.

**Q4.** Do any people go free or pay a different rate, such as organisers, leaders, drivers, children, guests or members on low incomes?

**A.** Nobody goes free; everyone pays an equal share. A guest is one more head, and the member who brought them pays it. Keep the dividing as its own swappable part, set with `COST_SPLITTER`, so we can do things like half price for juniors later.

**Q5.** Can someone who isn't going on the trip (such as an organiser who booked the hut, a dropped-out member, a non-member driver or the hut itself) be recorded as having paid, and be repaid without owing a share?

**A.** I haven't thought about that. Your call.

**Q6.** Can costs such as hut deposits be entered before the trip, and should shares recalculate automatically as people sign up or drop out, or be fixed at some point such as when the trip starts?

**A.** The figures get fixed when an organiser settles the trip, and that can only happen once the trip has started.

**Q7.** Should an organiser be able to add or remove people from the split by hand, for example someone who didn't turn up, or turned up without signing up?

**A.** I haven't thought about that. Your call.

**Q8.** Does the person who paid for something also pay their own share of it when they are going on the trip?

**A.** Yes, if they went they pay their share like everyone else.

**Q9.** If a trip is cancelled after money has been spent, who pays: those who had places, the club, or someone else?

**A.** I haven't thought about that. Your call.

**Q10.** Should people pay back those who actually fronted money (with as few payments as possible), or should everything go through one treasurer or organiser?

**A.** Pay back the people who fronted it, with as few payments as possible. Keep that as a separate part that can be swapped with `SETTLEMENT_PLANNER`, because clubs argue about the best way.

**Q11.** Should people be able to mark a payment as made so it is no longer shown as owed or chased? If so, who may mark it: the payer, the recipient, an organiser, or any of them?

**A.** I haven't thought about that. Your call.

**Q12.** If costs or attendance change after some people have already paid, should the settlement show only the remaining differences, including any refunds due?

**A.** I haven't thought about that. Your call.

**Q13.** Should a trip's costs be closed and locked at some point (for example when everyone is told what they owe or has paid), and if so who can close and reopen them, and how are late bills handled?

**A.** Yes. An organiser settles it, and only once the trip has started; that freezes the costs so nobody can add, change or delete them. An organiser can reopen it to fix a mistake or add a late bill, then settle again. Settling twice does nothing new.

**Q14.** May any member on the trip edit or delete any cost, or only costs they entered or paid, with organisers able to change anything?

**A.** A member can change or delete only their own entries. An organiser can change anything.

**Q15.** When a member adds a cost, may they name someone else as the payer, or only themselves unless they are an organiser? Should the person named be told?

**A.** Only themselves. If they leave out `paid_by` it means them, and naming someone else is refused. Organisers can record for anyone. Whether the named person is told, I haven't thought about; your call.

**Q16.** When you say a "member on the trip", do you mean only people with a confirmed place, or also people on the waiting list or holding an unanswered offer?

**A.** Only people who actually have a place and went. The waiting list and people with an unanswered offer aren't on the trip, so they can do nothing with its costs.

**Q17.** Should everyone on the trip see all names, shares, balances and payments, or only what they themselves owe or are owed (with organisers seeing everything)?

**A.** Only their own. A member who went sees the costs and the total, but of the settlement only their own share and the payments they're part of. Organisers see everything.

**Q18.** Should someone who has dropped out or been removed from the trip, but still has a share or payment, be able to see its costs and settlement and edit their own entries?

**A.** A late drop-out who still pays counts as having gone: they see the costs and their own share, like any member. Someone who dropped out earlier sees nothing.

**Q19.** When should people be emailed about money: each time a cost is added, changed or deleted, only once an organiser says the amounts are final, or at some other time?

**A.** Once, when an organiser settles the trip. Settling again sends nothing new.

**Q20.** Who should receive money emails: only those who owe, those owed too, the payer, everyone sharing the cost, everyone on the trip, or organisers?

**A.** Only the people who owe, with the amount and who to pay.

**Q21.** Should unpaid people get automatic reminder emails, and if so how often and when should they stop?

**A.** I haven't thought about that. Your call.

**Q22.** How do people actually pay each other (bank transfer, cash), and should the service or its emails ever store or show phone numbers, email addresses or bank details, or just names?

**A.** I haven't thought about that. Your call.

**Q23.** If a member who still owes or is owed money is removed from the club, should removal be blocked, or should their name and balance stay on record, and visible to whom?

**A.** I haven't thought about that. Your call.

**Q24.** Do you collect deposits or a fixed trip fee in advance that should count against what people owe?

**A.** I haven't thought about that. Your call.

**Q25.** Does the club ever subsidise a trip from its funds, or keep a float that it pays from and collects into?

**A.** I haven't thought about that. Your call.

**Q26.** Do you need to record refunds or money received back, such as a returned hut deposit, for example as a negative cost?

**A.** No negative costs. A cost needs a description and an amount above zero.

**Q27.** Do members ever bring guests or non-members whose share someone else covers, and does this need handling now?

**A.** Yes. A guest counts as one more head, placed right after the member who brought them, and that member pays the guest's share. The guest isn't in the system, so the host answers for them.

**Q28.** Should the service keep a history of who added, changed or deleted each cost, to settle disputes? If so, may everyone on the trip see it or only organisers?

**A.** Yes, every add, change and delete, with who, when, and the figures before and after. Only organisers can read it.

**Q29.** If a total doesn't divide exactly into pence, is it fine for some people to pay a penny more, or should the payer or club absorb the difference?

**A.** Fine. The odd pennies go one each to the first people in sign-up order, and each cost is divided on its own. So 1.00 among three is 34, 33, 33.

**Q30.** Should balances stay separate for each trip, or might you want them netted across several trips?

**A.** I haven't thought about that. Your call.

**Q31.** Are all costs in pounds sterling, or are trips abroad in other currencies likely?

**A.** Pounds usually, but the currency sign should be a setting, `currency_symbol`, defaulting to £, so the club can change it.

**Q32.** The sign-up service can't record a guest today. Should this work add that, and if so who records a guest (the member themselves, when signing up or later, or only an organiser), and can a member have more than one?

**A.** I haven't thought about that. Your call.

**Q33.** Does a guest take up one of the trip's places and count in `places_taken`? If the trip is full, do the member and guest wait together, or can the member go without the guest?

**A.** I haven't thought about that. Your call.

**Q34.** If someone drops out late and their place (or their guest's) is filled from the waiting list by someone who goes, does the one who dropped out still pay a share?

**A.** Yes, they still pay their share, and their guest's, because the minibus was booked for them. That's `late_dropout_pays`, on by default.

**Q35.** Up to when can a guest be added or removed, including after the trip has started (for example if the guest didn't turn up or came unannounced), and by whom?

**A.** I haven't thought about that. Your call.

**Q36.** If someone presses drop out after the trip has started but before it is settled (say they didn't turn up), should they still pay as a late drop-out even when `late_dropout_pays` is turned off?

**A.** No. When `late_dropout_pays` is off, a late drop-out owes nothing and sees nothing.

**Q37.** If someone is owed money for a cost but didn't go (say they paid the hut deposit, then dropped out early), should they be able to see that cost and the payments owed to them, even though early drop-outs otherwise see nothing?

**A.** I haven't thought about that. Your call.

**Q38.** If reopening and settling again changes what people owe, the no-second-email rule means they won't be told. Is that what you want, or should those whose amount or payee changed get a corrected email?

**A.** I haven't thought about that. Your call.

**Q39.** If the splitter, `late_dropout_pays` or settlement planner setting is changed later, should trips already settled keep exactly the figures people were emailed, even if an organiser reopens and re-settles them?

**A.** I haven't thought about that. Your call.

**Q40.** When an organiser records a cost with a member as the payer, does that count as the member's own entry, so they can change or delete it, or can only an organiser do so?

**A.** I haven't thought about that. Your call.

**Q41.** Can a late drop-out who still pays also add costs and change their own entries, or only view the costs and their share?

**A.** I haven't thought about that. Your call.

**Q42.** Before an organiser has settled a trip, should the settlement call show provisional figures based on who currently has a place, or show nothing until it is settled?

**A.** I haven't thought about that. Your call.

**Q43.** Besides half price for juniors, which change to who pays what do you think is most likely, such as drivers paying less, or some costs being shared by only some people?

**A.** I haven't thought about that. Your call.

**Q44.** When clubs argue about who should pay whom, what other way are you most likely to want, such as everything going through a treasurer?

**A.** I haven't thought about that. Your call.

**Q45.** Are you likely to want to record payments as made, or carry balances across trips, in a later version, so that I should leave room for it?

**A.** I haven't thought about that. Your call.

**Q46.** If nobody has settled a trip a while after it ran, should organisers get a reminder email, and if so after how long?

**A.** I haven't thought about that. Your call.
