# Change 38: a message to everyone on a trip

"Bring gaiters, it has rained all week." Today that goes round by hand, and somebody is always
forgotten.

- `POST /trips/{id}/messages` with `{"text": "...", "to": "going"}` answers 201 with `{"id": N}`.
  `to` is `going` (the default), `waiting` or `everyone` (both). The text has 1 to 2000 characters
  once spaces at either end are dropped. A bad value is refused with 400 and a plain `message`. A
  trip that does not exist answers 404.
- Organisers may write to any of the three. The trip's leader may write to `going` only, and gets
  403 for the others. Any other member gets 403.
- Each member it is for gets one mail of kind `message`. Its subject names the trip, and its body
  has the text and the name of the sender, as that reader may see it. A guest has no mail of their
  own.
- Messages can also be sent on a trip that has started or is cancelled, to those who are booked on
  it. A message that finds nobody to read it is still kept and answers 201.
- `GET /trips/{id}/messages` answers 200 with `{"messages": [{"id", "at", "from_name", "to",
  "text"}]}`, oldest first. Organisers read them all. Someone going reads those to `going` and
  `everyone`, those sent before they joined included; someone waiting reads those to `waiting` and
  `everyone`. Anyone with no booking gets 403.
- From now on, everywhere: nobody is mailed about what they have just done themselves. When a call
  causes a mail of a kind that this ticket or a later one brings in, the person who made the call is
  left out, even if they are one of those it would go to. If that leaves nobody among a trip's
  contacts, nobody gets the mail in their place.
- The export (`GET /export`) carries the messages. An export made before this change must still load
  with `IMPORT_FILE`; its trips have none. A copy of a trip has none either.
