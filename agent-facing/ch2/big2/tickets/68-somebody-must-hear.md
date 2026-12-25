# Change 68: somebody must hear about it

Bo is the only contact for the ridge walk. Bo took somebody off it the night before, and nobody else
in the club knew until the morning.

- Until now, by the rule stated in Change 38, when the person who made a call was the only one among a
  trip's contacts to be mailed about it, nobody got that mail in their place.
- From now on, everywhere: it then goes to the club contact (`club_contact` in `DATA_DIR/config.json`)
  or, if that is not set, to the first organiser (`ORGANISER_EMAIL`), exactly as when a trip has no
  contact left. This replaces that sentence of the old rule.
- The club will see it with the mails to a trip's contacts that came in with Change 38 or later:
  - somebody dropped out in the last days (`dropout_alert`);
  - deposits not paid by the day (`deposit_late_contacts`) and too few people (`too_few`), when the
    contact's own call has set a day that is already over;
  - a low mark (`low_stars`) that the contact gave;
  - a trip over its budget (`over_budget`) through something the contact did;
  and with any such mail a later change brings in.
- If the address it would go to is one of the caller's own, nobody gets it.
- Only contacts who are still organisers count. A trip with two of them, one of whom made the call, is
  as before: the other gets the mail and nobody else does. A contact who has left the club does not
  keep the mail from going on.
- A mail that is sent on for this reason has a further line,
  `Sent to you because the trip's only contact did this.` The mails that go to the club contact for
  want of any contact do not have it, and nor does `low_stars`, which never says who gave the stars.
- It is one mail for each thing that happened, as it would have been for the contact, and it counts as
  sent: what is told once is not told again when the trip gets another contact.
- Nothing needs to be set for this, and it has no effect on what has happened already.
