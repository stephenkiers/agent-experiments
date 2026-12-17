# Vision note: rooms, meals and trip costs, all in one go

**Draft. Never shown to an agent under test. The answerer reads this and `DECISIONS.md` as one record.**

This is an addition to the trip sign-up service in `../../signup/VISION.md`; the same club, the same
people, the same priorities. Read that note first. One ticket asks for three things that the club
thinks of as one trip: who sleeps where, who cooks and what is bought, and what it cost and who
pays whom.

## Who it is for

A few trips a year are weekends in a mountain hut: three or four rooms, a group of twenty or so, the
club cooking together, and real money spent on the minibus, the hut and the food. Today one organiser
keeps a room plan from a spreadsheet, a shopping list, and a running tally of who owes what, and
chases people by email afterwards.

- **Members.** Mostly over seventy. Some snore and know it, some will not sleep without a partner or
  a friend, a few cannot manage stairs, a few have allergies. They will not read a form; they will
  tell the organiser what they want and expect it to happen. They want a plain figure and one name
  to pay, and do not want to see what anyone else owes or eats or sleeps in.
- **The organiser.** Volunteer, often out of pocket. Wants the routine sorted by rule and the awkward
  cases left to a person: who must be kept together, who is allergic, who still owes.
- **The cook and the shopper.** Ordinary members who volunteered. They need to know what is safe and
  how many, not why.
- **The committee.** Cares that nobody is moved around without being told, that nobody is made ill,
  that diet detail, phone numbers, room plans and what people owe do not circulate, and that the club
  can change its own rules without calling a programmer.

## What matters, in order

1. **Nobody is left without a bed they were promised, nobody is made ill, nobody is charged for what
   is not theirs.** Luggage, food and money all follow from these.
2. **A person overrides the rule.** The organiser's placement, the organiser's last word on the
   accounts, and a cook's safe meal beat the tool's rule. The tool counts; a person decides.
3. **Safety beats convenience; privacy beats visibility.** Allergies flag hard and preferences do not;
   members see counts and short names, the organiser sees names.
4. **Fair.** People who tied up a place pay their part; guests are the host's responsibility; a person
   without a bed still eats and still shares the cost.
5. **A settled plan stays settled, and you cannot unbuy what is bought.**
6. **The same ease as the rest of the service.** Settings in the config file, wording in the template
   files, everything in the export, nothing lost when the server is killed, no more machinery than a
   club needs.

## How the person talks

As in the sign-up note: short, direct, with the reason ("Two people who ask for each other, yes. One
person asking is not a deal."; "Whoever booked it fronts it, the rest square up."). Gives the answer
to the question asked and no more. Talks about rooms and bunks, meals and shopping, and who owes
whom, never about "allocations" or "ledgers". Has not thought about odd pennies, guests, late
drop-outs, or people without a bed until the case is put to them.

## Where the three meet

The room plan, the meal headcount and the cost shares all start from the same list of people going.
They are not the same list: a person with no bed still eats and still pays, a late drop-out gives up
the bed and the dinner but not the bill, members see each other by short name wherever money and rooms
show them, and a restore of the club carries all three.
