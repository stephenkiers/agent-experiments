# Change 34: who to ring if something goes wrong

Last autumn someone broke an ankle and nobody knew whom to ring.

- `PUT /me/emergency` with `{"name": "...", "phone": "..."}` answers 200 and sets, or replaces, the
  caller's emergency contact. Both must be text of 1 to 100 characters once spaces at either end
  are dropped; otherwise 400 and a plain `message`. `DELETE /me/emergency` takes it away and
  answers 200, also when there was none.
- `GET /me` has `emergency`: `{"name", "phone"}`, or null.
- `PUT /members/{id}/emergency` and `DELETE /members/{id}/emergency` do the same for another member,
  organisers only (members get 403). A member who does not exist or has been removed answers 404.
- `GET /trips/{id}/emergency`, organisers only, answers 200 with `{"people": [{"member_id", "name",
  "guest_name", "emergency"}]}`: everyone going, in sign-up order, `guest_name` and `emergency` null
  where there is none. It answers for a trip that has started and for a cancelled one too. Members
  get 403, the trip's leader included. A trip that does not exist answers 404.
- An emergency contact is shown nowhere else, to nobody else, and is in no mail.
- A new setting in `DATA_DIR/config.json`: `emergency_required`, true or false, default false, which
  changes nothing. Any other value stops the server from starting with one plain line. When it is
  true, a member with no emergency contact who signs up for a trip they are not booked on is
  refused with 409 and a plain `message`, whether they would have a place or wait. It does not
  refuse a sign-up an organiser makes for someone else, accepting an offered place, or a change to
  a booking they already have (such as adding a guest). Nobody loses a booking by taking their
  contact away.
- The export (`GET /export`) carries emergency contacts. An export made before this change must
  still load with `IMPORT_FILE`; its members have none.
