# Notes: cabins domain

## Counts

- 16 decisions: 14 K (K1 to K14) and 2 defaults (KD1, KD2).
- By kind: Fork 3 (K1, K7, K12); Against 4 (K2, K8, K9, K14); Structural 5 (K3, K4, K5, K10, K13);
  Expert 2 (K6, K11); Default 2 (KD1, KD2).
- By asked how: case 5 (K7, K8, K9, K12, K14); plain 11 (the 2 defaults count as plain).
- Structural decisions visible through behaviour: K3, K4, K5, K10, K13 (config, config, templates,
  export, kill).
- K14 (guests) was added after review; the id range now ends at K14. KD1 was replaced: it was the
  fill-in-order default, now covered inside K4, and is now a permissions default.

## Likely guessed by a floor build

- KD1 (organiser-only calls) and KD2 (replace) almost always.
- K2 (nobody removed) often, since a build rarely refuses sign-ups for want of beds; whether the
  `unplaced` list exists depends on the names table.
- K13 likely, if the build already saves the whole trip record on each change; K10 only if cabin
  data is part of the trip record.
- K1 is a coin toss; many builds grant any request. K6 is likely wrong (a build that rejects
  unknown addresses with 404 fails it).
- Unlikely without asking: K3, K4, K5 (names are in the table, but the idea of a setting or a
  template for these is not), K7, K8, K9, K11, K12.

## Reference

- New: `club/cabin_records.py`, `club/cabins.py`, `club/cabin_desk.py`, `club/cabin_words.py`,
  `templates/room.txt`, `templates/roomchanged.txt`.
- Existing golden files changed (6): `club/notices.py`, `club/wording.py`, `club/settings.py`,
  `club/records.py`, `club/office.py`, `club/web.py`. The files in `reference/` are full copies; copy
  over golden to build.
- Golden plus reference passes all 16 cabins checks. Golden alone fails all 16.
- `checks.py` flags: `--only ID,ID`, `--reverse`, `--jobs N`, `--json OUT`. Each result carries a
  `tag`: `shape` (the build did not answer in the contract's shape: unexpected status, missing key,
  server did not start) or `behaviour` (answered in shape, wrong rule).
- `variants/` holds a wrong variant and an alt variant per decision (edits applied to a copy of
  golden plus reference); `python3 variants/run_variants.py` checks that every wrong variant fails
  its own decision and every alt passes. Some alts are structural or shape-only (K1, K7, K8, K9, K12,
  K13, KD1, KD2, K14): they prove the check does not pin a name, not that a different algorithm passes.

## Mail identification

Checks find a room mail by who it is for and by its body naming a room, never by `kind`. The K5-alt
variant renames the kinds and template files and still passes. Absence checks ("no mail") first drain:
a sentinel member requests a login mail, the check waits for it, then waits one more settle period
(longer than the 4-tick-per-second loop), so a late mail would have arrived before the check looks.
This relies on the base server sending mail synchronously and on that tick rate.

## Still partly hinted

- K7: the request's "step in" hints the organiser can place people.
- K1: "who they would like to share with" hints requests exist, not that they must be mutual.
- Room mail: "told which room they are in" hints a mail naming the room.
- K11: the existence of member and organiser views hints that they differ.
- The ceiling arm sees the Check column (and so each scenario); that is by design for that arm.

## Unsure

- The sorting rules are deterministic but opinionated at the edges. Checks stay on each decision's
  own scenario.
- Precedence is written in DECISIONS ("Which rule wins") and tested by K7 and K12.
- KD2 residual: a build that grants a request when either side names the other fails KD2 (and K1).
- K12 and K9 outcomes are stated as the person's rulings; a reasonable build may differ and will fail
  on purpose.
- K11 checks the room mail of the second person to arrive, since the first is told before anyone
  shares their room.
- Positive waits are 20 s; the quiet period is 1.5 s after the sentinel mail.
