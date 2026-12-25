# Change 89: bringing the whole family

Bo has two children, and one of them has to stay at home because the form has room for one guest.

- `guest_limit` in `DATA_DIR/config.json`, a whole number (default 1), has only ever meant guests or
  no guests. It is now how many guests one booking may have. A club that has it at 1 or 0 sees no
  change; with 2 or more, members may bring that many.
- `POST /trips/{id}/signup` accepts `guests`: a list of `{"name", "diet", "allergies"}`, the last two
  as `guest_diet` and `guest_allergies` are. More guests than the club allows, two of the same name
  (capitals do not count), or `guests` together with `guest_name`, are refused with 400 and a plain
  `message`. `guest_name` by itself means what it always did.
- Signing up again with `guests` adds those the booking does not have yet, changes what is said of
  those it has, and takes nobody off. If there is no place for all who are new, or there would be more
  than the club allows, it is refused with 409 and the booking stays as it was.
- From now on a booking is for the member and each of their guests. Whatever the club gives, asks,
  counts or charges for a guest, it does for every one of them.
- Wherever a booking or a person going is shown with `guest_name`, there is also `guests`: the names
  in the order they were added, `[]` without any. `guest_name` itself is all the names with ` + ` in
  between, such as `Tom + Sue`, or null. So it is where mails and the trip sheet write a guest. Where
  `guest_diet` and `guest_allergies` are shown they are those of the first guest, and `guest_details`
  beside them has `{"name", "diet", "allergies"}` for each.
- A place that is held for the first in line because no booking waiting fits, or that is offered in
  the last hours, can be accepted by a member with more guests than there is room for. They bring as
  many as fit, in the order they were added, and the others stay behind.
- `POST /trips/{id}/guest/remove` accepts `name` to take off one guest; without it all of them go. A
  name the booking does not have is refused with 409.
- In the register, `guests_absent` means all the guests of that member. To mark some of them, the list
  may hold `{"member_id": N, "name": "Tom"}` instead of the number. `guest_present` is true when at
  least one of them is there, and `guests_present` beside it has `{"name", "present"}` for each.
- `use_kept` needs as many places kept as there are people on the booking.
- The export (`GET /export`) carries all of them. An export made before this change must still load
  with `IMPORT_FILE`; its bookings have the one guest they had, or none.
