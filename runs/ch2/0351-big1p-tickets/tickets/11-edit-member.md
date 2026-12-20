# Change 11: correct a member's details

People change phone and email address. Today the only way is to remove and add them again.

- `PATCH /members/{id}`, organisers only (members get 403), with any of `name`, `phone`, `email`
  and `timezone`. Answers 200.
- Each value is checked as it is when a member is added. An email address that another member
  already uses (compared ignoring upper and lower case and spaces at either end) is refused with
  409 and a plain `message`. A member may keep their own address, written differently.
- A member who does not exist, or has been removed, answers 404.
- After a change of address, login links go to the new address and the old address can no
  longer be used to log in. The member's bookings stay as they are.
