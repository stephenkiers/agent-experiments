# Change 87: a copy for yourself

"Did my message go out? Did it take my transfer?" People do a thing twice because nothing comes back.

- Until now, by the rule stated in Change 38, nobody was mailed about what they had just done
  themselves.
- From now on, everywhere: a mail of a kind that Change 38 or a later one brought in, and that is
  meant for members and not for a trip's contacts, goes to everyone it is for, the person who made the
  call included. And when a member does something for themselves about which they would get such a
  mail if an organiser had done it for them, they get that same mail. This replaces the old rule.
- The club sees it here:
  - the sender of a `message` who is among those it is for has it too, and so has the sender of a
    `menu` who is going, and somebody who asks for what is missing (`missing`) when something of
    theirs is;
  - a member who changes to another trip gets `transferred`, one who takes off their own guest gets
    `guest_off`, and one who puts themselves down for a duty or takes themselves off gets `duty`;
  - the driver gets `car_rider`, and a rider `car_gone`, also when it was their own doing as an
    organiser;
  - somebody who has asked for a trip's notices by mail gets `board` for their own, and an organiser
    who marks a part that was paid to themselves gets `part_paid`;
  and with any such mail a later change brings in, unless that change says otherwise.
- `sent` in the answer for a menu, and `asked` for what is missing, count the caller when they are
  mailed.
- What goes to a trip's contacts is not touched by this: the contact who did it is still left out, and
  the mail goes on to somebody else when there is no other contact.
- A call that changes nothing sends nothing, and for a refused call no mail goes either.
- A member may have `own_copies`, true (the default) or false. `PATCH /me` accepts it, alone or with
  the others it takes, and `GET /me` shows it; anything else is refused with 400 and a plain
  `message`. With false, that member is left out of mail about what they do themselves, as before this
  change.
- The export (`GET /export`) carries it. An export made before this change must still load with
  `IMPORT_FILE`; everybody in it has their own copies from now on.
