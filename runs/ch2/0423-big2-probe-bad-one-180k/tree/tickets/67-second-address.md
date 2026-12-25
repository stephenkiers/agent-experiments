# Change 67: a second address for mail

Half of the couples in the club want both of them to get the mail.

- A member may have a `second_email`, or null for none, which is the default. `PATCH /me` accepts it,
  alone or with the others it takes, and so do `POST /members` and `PATCH /members/{id}`. `GET /me`
  shows it.
- It is checked like a member's email address: 400 for something that is not one. Refused with 409: an
  address that another member has, as their first or their second one, and the member's own first
  address. From now on nobody can be given as their first address one that is another member's second.
  Capitals and spaces at either end make no difference. Each refusal has a plain `message`.
- From the moment it is set, a mail to a member is a mail to both addresses: the same kind, subject
  and body, once to each. This is so for every mail the club sends to a member, as a contact of a trip
  too, whenever it was brought in. Where something says that a member gets one mail, that is one to
  each address.
- The one exception is the login link: it goes only to the address it was asked for with. Both
  addresses can ask, and either link logs in the same member. At most three links an hour go to each,
  as today.
- The club contact (`club_contact` in `DATA_DIR/config.json`) is an address and not a member. A mail
  that goes there goes there once, whoever's address it is.
- In everything else the first address is the member's address: in the log, as the address for
  replies, and when members name each other for sharing a room.
- After a second address is changed or cleared, a link that was sent to it no longer logs anybody in.
  Setting, changing or clearing it sends no mail.
- When two entries for the same person are made into one, the one who stays takes the double's second
  address if they have none. The double's first address does not become their second.
- The export (`GET /export`) carries it. An export made before this change must still load with
  `IMPORT_FILE`; nobody in it has a second address.
