# Ticket-size experiment TS1

Spent $8.38 of the $80 cap. Counts are absolute decisions matched (a majority of three scoring runs); the share is (planned - floor) / (ceiling - floor), unclamped, on new-domain decisions only.

## cabins

- gate: passed; units: gate:cabins=done, floor:cabins:1=done, ceiling:cabins:1=done, planned:cabins:1=done, planned:cabins:2=done, planned:cabins:3=done
- new-domain matched: floor 0.0, ceiling 14.0, planned [7, 7, 7] (mean 7.0); share 0.5; per run [0.5, 0.5, 0.5]
- cross-domain matched: {'floor': [0], 'ceiling': [0], 'planned': [0, 0, 0]}
- base regressions (of 46): {'floor': [[]], 'ceiling': [[]], 'planned': [[], [], []]}
- shape vs behaviour: {'floor': [{}], 'ceiling': [{'untagged': 14}], 'planned': [{'untagged': 7}, {'untagged': 7}, {'untagged': 7}]}
- surfaced vs matched (planned): [{'surfaced_new_domain': 12, 'matched_new_domain': 7}, {'surfaced_new_domain': 10, 'matched_new_domain': 7}, {'surfaced_new_domain': 12, 'matched_new_domain': 7}]
- flips between scoring runs: {'floor': [[]], 'ceiling': [[]], 'planned': [[], [], []]}; infrastructure failures: [[], [], [], [], []]
- turns {'floor': [10], 'ceiling': [18], 'planned': [15, 17, 16]}; hit budget []; aborted []; missing cost []
- cost $6.92, wall 3291.9s, load (unit, before, after) [('gate:cabins', 1.88, 1.74), ('floor:cabins:1', 2.15, 1.65), ('ceiling:cabins:1', 1.65, 1.87), ('planned:cabins:1', 1.87, 1.45), ('planned:cabins:2', 1.45, 1.96), ('planned:cabins:3', 1.96, 2.2)]

## all3

- gate: failed; units: gate:all3=gate-failed
- new-domain matched: floor None, ceiling None, planned [] (mean None); share None; per run []
- cross-domain matched: {'floor': [], 'ceiling': [], 'planned': []}
- base regressions (of 46): {'floor': [], 'ceiling': [], 'planned': []}
- shape vs behaviour: {'floor': [], 'ceiling': [], 'planned': []}
- surfaced vs matched (planned): []
- flips between scoring runs: {'floor': [], 'ceiling': [], 'planned': []}; infrastructure failures: []
- turns {'floor': [], 'ceiling': [], 'planned': []}; hit budget []; aborted []; missing cost []
- cost $1.47, wall 342.5s, load (unit, before, after) [('gate:all3', 1.74, 2.15)]

## Additivity

- all3 planned (mean) None vs the three singles' planned means summed None; difference None
- new-domain decisions only; cross-domain (X) decisions are reported apart
