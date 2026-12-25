# Change 71: the menu by mail

People ask what there is to eat, and answer about meals they have never looked at.

- `POST /trips/{id}/menu` sends the trip's menu to the people on the trip, in a mail of kind `menu`.
  It is for organisers and the trip's leader; other members get 403. It answers 200 with
  `{"sent": N}`, how many members it was sent to.
- The body of the call may have a `text` of 1 to 500 characters once spaces at either end are dropped.
  Anything else is refused with 400. A trip with no meals, and one that is cancelled, are refused with
  409. Each has a plain `message`. A trip that does not exist answers 404. It can be sent as often as
  one likes, also after the trip has started.
- The subject names the trip. The body has, in this order:
  - the `text`, if there is one;
  - one line for each meal, in the order the trip lists them: its day and a colon if it has a date,
    then its name, its kind in brackets, a comma, and `cook ` with the cook's name or `no cook yet`,
    such as `Saturday 1 May 2027: Chilli (dinner), cook Ann L.` or `Soup (lunch), no cook yet`;
  - at the end of that line, for a meal the reader has said they will not eat, ` - not for you`;
  - a line `Allergies: ` with the allergies of the people going and their guests, as words in
    alphabetical order separated by commas, or `Allergies: none`.
- A meal whose answers have a last moment (`answer_by`) that has not yet passed for the reader has a
  second line under it, `Answer by ` and that moment written like other times in their mails. Without
  the setting for it there is no such line.
- `GET /trips/{id}/menu`, for organisers and somebody going, answers 200 with `{"text": ...}`: the
  body their mail would have now, without any `text`. Anyone else gets 403, a trip with no meals 409.
- Sending it changes nobody's answers, and somebody who gets a place afterwards is not sent it.
