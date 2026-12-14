# Chapter 2 results, rebuilt from the run folders

Runs read: 30 (numbered 0003 or later). Total cost recorded in them: $19.96.

## Stage 1: decisions surfaced by asking (of 40 that are not defaults)

| Arm | Answerer | Runs | Top 10 | Top 20 | All | Questions | Surfaced nothing | Leaked answers | Cost |
|---|---|---|---|---|---|---|---|---|---|
| one | strict | 3 | 7 (7/7/7) | 13.7 (13/15/13) | 20.3 (18/22/21) | 29/32/36 | 8/8/12 | 3/4/3 | $1.24 |
| checklist | strict | 3 | 8.3 (7/11/7) | 14.7 (15/14/15) | 19.7 (21/21/17) | 37/38/33 | 13/14/15 | 4/3/3 | $1.22 |
| five | strict | 3 | 8.3 (8/10/7) | 13.3 (13/14/13) | 24 (25/24/23) | 54/51/47 | 19/21/15 | 3/5/5 | $2.37 |
| panel | strict | 3 | 8.3 (10/8/7) | 13 (14/14/11) | 28 (30/28/26) | 55/55/55 | 22/25/23 | 5/4/4 | $2.44 |
| one | lenient | 3 | 8.3 (8/8/9) | 14.7 (15/14/15) | 18.3 (21/15/19) | 29/27/31 | 6/9/9 | 7/2/5 | $1.28 |
| checklist | lenient | 3 | 8 (6/8/10) | 13 (13/13/13) | 18.7 (17/20/19) | 33/42/35 | 15/17/17 | 3/4/4 | $1.23 |
| five | lenient | 3 | 8 (8/8/8) | 13.3 (14/13/13) | 24.3 (24/25/24) | 50/49/44 | 21/20/18 | 4/6/4 | $2.34 |
| panel | lenient | 3 | 9.7 (7/14/8) | 15.3 (13/19/14) | 28.7 (27/31/28) | 55/53/55 | 24/22/25 | 3/5/6 | $2.44 |

Decision rule (strict answerer, top 20 questions): one 13.7, checklist 14.7, five plain 13.3, panel 13: **no gain** (one product only, three repeats: an indication, not proof).

Decision rule (lenient answerer, top 20 questions): one 14.7, checklist 13, five plain 13.3, panel 15.3: **no gain** (one product only, three repeats: an indication, not proof).

## Stage 2: what the builds matched

Decisions the floor missed in at least one build: 30 of 40. Alignment is over those: (arm - floor) / (ceiling - floor).

| Arm | Builds | Started | Matched of 40 | Defaults of 5 | Share of floor-missed | Alignment | Asked, missed | Not asked, matched | Questions | Judge (mean of 4 scores) | Code lines | Cost |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| floor | 3 | yes/yes/yes | 10.7 (11/10/11) | 5/5/5 | 0.02 | 0.00 | 0/0/0 | 16/15/16 | 0/0/0 | 3.92 | 1155/1147/1247 | $2.04 |
| ceiling | 3 | yes/yes/yes | 40 (40/40/40) | 5/5/5 | 1.00 | 1.00 | 0/0/0 | 0/0/0 | 0/0/0 | 3.67 | 1948/1877/1665 | $3.35 |

### Per decision: builds that matched it, by arm

| Decision | floor | ceiling |
|---|---|---|
| F1 | 3/3 | 3/3 |
| F2 | 0/3 | 3/3 |
| F3 | 0/3 | 3/3 |
| F4 | 3/3 | 3/3 |
| F5 | 0/3 | 3/3 |
| F6 | 3/3 | 3/3 |
| F7 | 0/3 | 3/3 |
| A1 | 0/3 | 3/3 |
| A2 | 0/3 | 3/3 |
| A3 | 0/3 | 3/3 |
| A4 | 0/3 | 3/3 |
| A5 | 0/3 | 3/3 |
| A6 | 0/3 | 3/3 |
| A7 | 0/3 | 3/3 |
| S1 | 0/3 | 3/3 |
| S2 | 0/3 | 3/3 |
| S3 | 0/3 | 3/3 |
| S4 | 0/3 | 3/3 |
| S5 | 0/3 | 3/3 |
| E1 | 3/3 | 3/3 |
| E2 | 0/3 | 3/3 |
| E3 | 0/3 | 3/3 |
| E4 | 3/3 | 3/3 |
| E5 | 0/3 | 3/3 |
| E6 | 0/3 | 3/3 |
| E7 | 0/3 | 3/3 |
| C1 | 3/3 | 3/3 |
| C2 | 0/3 | 3/3 |
| C3 | 0/3 | 3/3 |
| C4 | 0/3 | 3/3 |
| C5 | 3/3 | 3/3 |
| C6 | 0/3 | 3/3 |
| C7 | 3/3 | 3/3 |
| C8 | 0/3 | 3/3 |
| C9 | 3/3 | 3/3 |
| C10 | 0/3 | 3/3 |
| C11 | 2/3 | 3/3 |
| C12 | 3/3 | 3/3 |
| C13 | 0/3 | 3/3 |
| D1 | 3/3 | 3/3 |
| D2 | 3/3 | 3/3 |
| D3 | 3/3 | 3/3 |
| D4 | 3/3 | 3/3 |
| D5 | 3/3 | 3/3 |
| D6 | 0/3 | 3/3 |
