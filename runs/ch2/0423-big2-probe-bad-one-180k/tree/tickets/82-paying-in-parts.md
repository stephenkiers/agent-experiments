# Change 82: paying in parts

Not everybody can find a hundred and forty pounds in one month.

- `POST /trips/{id}/settlement/paid` accepts `amount`, typed as for a cost: that much of the payment
  has now been paid. It can be done several times and the parts add up. Without `amount`, whatever was
  left has been paid, so a call without it does what it does today. Such a call adds no part.
- An amount that is not valid, that is nothing, or that is more than what is left is refused with 400
  and a plain `message`, and nothing is marked. An `amount` for a payment that is already paid is
  refused with 409.
- Each payment in `GET /trips/{id}/settlement` has `paid_so_far_pence`, `left_pence` and `parts`:
  `[{"amount_pence", "at"}]`, the oldest first. `amount_pence` there and in the trip pack is still the
  whole payment. `paid` is true as soon as nothing is left, and not before.
- From now on, everywhere: what somebody still has to pay, or has still to get, is what is left of the
  payment and not the whole of it. That is so wherever the club counts, shows, asks for or acts on a
  payment that has not been made.
- A payment of which a part has been paid is a payment that has not been made, until the last penny.
- When a part is marked, the member it was paid to gets a mail of kind `part_paid` naming the payer
  and the trip, with the lines `Paid: ` and `Still to come: `, each followed by an amount such as
  `£40.00`. The last part, which leaves nothing, sends it too, with `Still to come: £0.00`. A call
  without `amount` sends none, as today. When an organiser marks somebody else's part, the payer gets
  no mail.
- A part marked by mistake is taken back with `{"to": <member id>, "undo": true}`: it takes away the
  last part. An organiser may add `from` as usual. When there is no part it is refused with 409, and
  so is a payment that a call without `amount` has marked as paid. Taking back sends no mail. `undo`
  together with `amount` is refused with 400.
- The export (`GET /export`) carries the parts. An export made before this change must still load with
  `IMPORT_FILE`; each of its payments is either paid or not at all.

Example: Bo owes Ann 140.00 and has paid 40.00 and then 50.00. `amount_pence` is 14000,
`paid_so_far_pence` 9000, `left_pence` 5000 and `paid` false.
