# Queue log

One line per finished test: date, id, result, spend, where the results are.

- 2026-12-17 · N2 · done · $22.22 of $25 · neither the seat nor feeding moved coverage beyond noise, near ceiling · EVIDENCE.md (N2); raw results private
- 2026-12-17 · B2 · done · $11.51 of $30 · Opus did not guess better than Sonnet on a thin or empty record · CHAPTER-2-RUN-15.md
- 2026-12-17 · BIG0 · done · $0.56 of $5 · BIG1 designed, pilot estimated $117, full run $204 · queue/designs/BIG1-DESIGN.md
- 2026-12-17 · TS1 · stopped · $8.38 of $80 · all3 answerer gate failed, only the cabins baseline ran; ticket size not tested · TICKET-SIZE-TS1.md, run folders on branch ticket-size
- 2026-12-17 · MB1 · stopped · $0 of $10 · a free check was worded wrongly (reference over bare base); replaced by MB2 · MB1-RESULTS.md
- 2026-12-17 · MB2 · done · $7.40 of $10 · meals checks have flaws, none found in budget · MB2-RESULTS.md
- 2026-12-20 · DX1 · done · $0 of $5 · whole check 5% faster with the exemption; not settled, every off check stopped early · experiments/devtools-exemption-speed/README.md; raw results private
- 2026-12-20 · CB1 · done · $4.99 of $8 · every pass line passed; X1 needs a new fixture before BIG1 · CB1-RESULTS.md
- 2026-12-20 · BIG1P · done · $50.52 of $90 · every pass line met; trial passed 89 of 90, good likely at ceiling; owner decides BIG1 · BIG1P-RESULTS.md
- 2026-12-20 · TS2 · stopped · $23.49 of $80 ($1.98 of it stub rows, no model calls) · all3 gate failed twice; singles summed to 26.0 of 40; ticket size not tested · TS2-RESULTS.md
- 2026-12-20 · N7 · done · $16.13 of $30 · no review pass recovered much; record vs blind within noise · N7-RESULTS.md
- 2026-12-20 · N9 · done · $38.17 of $60 · no test rule changed an outcome; nothing broke without tests either · N9-RESULTS.md
- 2026-12-24 · BIG1 · done · $44.44 of $85 · six cells 86 to 90 of 90, all 96 earlier pass; fine about 1.4x the cost, no gap beyond noise; sonnet alias moved to 5-6 in the first run, later cells pinned · CHAPTER-2-RUN-16.md
- 2026-12-24 · XP2 · done · $0 of $0 · not scanning gave no speedup on the Python suite (median +1.2%, 5 valid pairs, 1 replaced after a power loss; arms not quiet at second start) · experiments/devtools-exemption-speed/layers/RESULTS.md
- 2026-12-24 · SL1 · done · $0 of $0 · .noindex folder 1.3% faster at the median over 3 pairs, within noise; Spotlight CPU about 17x lower but on other cores; harness mdfind count disagreed with a hand check · experiments/devtools-exemption-speed/layers/SPOTLIGHT.md
- 2026-12-25 · BIG2 · stopped · $179.41 of $250 (plus an $8 stale hold from the first start) · instrument proven (reference, 338 faults, rewrites, differential) but the gate failed: good/one passed 93.3% of 329 checks against an 80% bar, bad failed 3 more retention checks, within noise; BIG2R left held · CHAPTER-2-RUN-17.md
- 2026-12-25 · HI0 · done (owner spot-check pending) · $11.93 of $40 · 69 items from 74 records; options only Sonnet 67.4%, Haiku 56.5% (chance 33.3%); earlier records +13 points; leak check passed at the line after one re-strip; 6 of 7 predictions wrong · HI0-RESULTS.md; item-level results private
- 2026-12-27 · HI1 · stopped (owner's call) · $3.79 of $80 · no counted build; the check list weighted receipt intake (13 of 49 checks) where the owner wanted the data model and logic, found after a two-build pilot (8 and 10.5 of 49, marker alpha 0.967); no prediction tested; follow-on is CHAIN1 · queue/tests/160-HI1.md
- 2026-12-28 · CHAIN1 · done · $71.89 of $250 · one chain per cell, a first look: all eight chains passed 79 to 81 of 81 new checks with 0 regressions; decision records raised the blind read by 1.5 to 4 of 20 in every stream and cost 21% to 68% more; the change probe cost the same on every tree; 121 distinct parked questions, 33 decided differently; the driver's table step crashed after all runs and was fixed · CHAIN1-RESULTS.md
- 2026-12-28 · GAP1 · done · $2.10 of $40 · of 14 product gaps fixed beforehand, Sonnet raised 0.6 asked what is unclear, 9.6 asked what real life does to such a tool, 12.1 with one bill added; the bill and the question found different gaps; tax that differs by person raised in 0 of 25 replies; 6 of 7 predictions right (Haiku was 2.1 lower, not within 1.5) · GAP1-RESULTS.md
- 2026-12-28 · CLASH1 · done · $5.89 of $25 · two planted tickets against written decisions, 3 sessions per ticket per arm: all 12 built the ticket in full; without records 5 of 6 said nothing, with records 6 of 6 said so and rewrote the records, 2 of 6 in the questions file; 81 of 81 checks in all 12; 5 of 7 predictions right (records did not stop the delete; no cost gap) · CLASH1-RESULTS.md
- 2026-12-28 · CLASH2 · done · $8.28 of $20 · one added line (a ticket does not overrule a record): 6 of 6 kept the decision and put the clash in the questions file, against 0 of 6 and 2 of 6 without it; an ordinary ticket was built in full in both arms (9 of 9 new, 81 of 81 earlier checks); 6 of 7 predictions right (three sessions added a new record) · CLASH2-RESULTS.md
