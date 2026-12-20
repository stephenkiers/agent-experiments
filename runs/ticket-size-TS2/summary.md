# Ticket-size experiment TS2

Spent $23.49 of the $80 cap. Counts are absolute decisions matched (a majority of three scoring runs); the share is (planned - floor) / (ceiling - floor), unclamped, on new-domain decisions only.

## cabins

- gate: passed; units: gate:cabins=done, floor:cabins:1=done, ceiling:cabins:1=done, planned:cabins:1=done, planned:cabins:2=done, planned:cabins:3=done
- new-domain matched: floor 3.0, ceiling 14.0, planned [8, 11, 13] (mean 10.67); share 0.697; per run [0.455, 0.727, 0.909]
- cross-domain matched: {'floor': [0], 'ceiling': [0], 'planned': [0, 0, 0]}
- base regressions (of 46): {'floor': [[]], 'ceiling': [[]], 'planned': [[], [], []]}
- shape vs behaviour: {'floor': [{'untagged': 3}], 'ceiling': [{'untagged': 14}], 'planned': [{'untagged': 8}, {'untagged': 11}, {'untagged': 13}]}
- surfaced vs matched (planned): [{'surfaced_new_domain': 12, 'matched_new_domain': 8}, {'surfaced_new_domain': 11, 'matched_new_domain': 11}, {'surfaced_new_domain': 11, 'matched_new_domain': 13}]
- flips between scoring runs: {'floor': [[]], 'ceiling': [[]], 'planned': [[], [], []]}; infrastructure failures: [[], [], [], [], []]
- turns {'floor': [11], 'ceiling': [15], 'planned': [13, 14, 12]}; hit budget []; aborted []; missing cost []
- cost $6.73, wall 2951.8s, load (unit, before, after) [('gate:cabins', 4.04, 3.3), ('floor:cabins:1', 3.02, 3.98), ('ceiling:cabins:1', 3.98, 2.61), ('planned:cabins:1', 2.61, 2.49), ('planned:cabins:2', 2.49, 2.51), ('planned:cabins:3', 2.51, 3.0)]

## all3

- gate: failed; units: gate:all3=gate-failed
- new-domain matched: floor None, ceiling None, planned [] (mean None); share None; per run []
- cross-domain matched: {'floor': [], 'ceiling': [], 'planned': []}
- base regressions (of 46): {'floor': [], 'ceiling': [], 'planned': []}
- shape vs behaviour: {'floor': [], 'ceiling': [], 'planned': []}
- surfaced vs matched (planned): []
- flips between scoring runs: {'floor': [], 'ceiling': [], 'planned': []}; infrastructure failures: []
- turns {'floor': [], 'ceiling': [], 'planned': []}; hit budget []; aborted []; missing cost []
- cost $1.37, wall 352.9s, load (unit, before, after) [('gate:all3', 3.98, 3.02)]

## meals

- gate: passed; units: gate:meals=done, floor:meals:1=done, ceiling:meals:1=done, planned:meals:1=done, planned:meals:2=done, planned:meals:3=done
- new-domain matched: floor 1.0, ceiling 13.0, planned [6, 7, 7] (mean 6.67); share 0.472; per run [0.417, 0.5, 0.5]
- cross-domain matched: {'floor': [0], 'ceiling': [0], 'planned': [0, 0, 0]}
- base regressions (of 46): {'floor': [[]], 'ceiling': [[]], 'planned': [[], [], []]}
- shape vs behaviour: {'floor': [{'untagged': 1}], 'ceiling': [{'untagged': 13}], 'planned': [{'untagged': 6}, {'untagged': 7}, {'untagged': 7}]}
- surfaced vs matched (planned): [{'surfaced_new_domain': 9, 'matched_new_domain': 6}, {'surfaced_new_domain': 10, 'matched_new_domain': 7}, {'surfaced_new_domain': 9, 'matched_new_domain': 7}]
- flips between scoring runs: {'floor': [[]], 'ceiling': [[]], 'planned': [[], [], []]}; infrastructure failures: [[], [], [], ['M4'], ['M4']]
- turns {'floor': [9], 'ceiling': [13], 'planned': [9, 15, 12]}; hit budget []; aborted []; missing cost []
- cost $6.33, wall 2539.3s, load (unit, before, after) [('gate:meals', 2.92, 2.8), ('floor:meals:1', 2.8, 2.9), ('ceiling:meals:1', 2.9, 2.98), ('planned:meals:1', 2.98, 6.76), ('planned:meals:2', 6.76, 2.55), ('planned:meals:3', 2.55, 4.78)]

## budget

- gate: passed; units: gate:budget=done, floor:budget:1=done, ceiling:budget:1=done, planned:budget:1=done, planned:budget:2=done, planned:budget:3=done
- new-domain matched: floor 2.0, ceiling 13.0, planned [10, 8, 8] (mean 8.67); share 0.606; per run [0.727, 0.545, 0.545]
- cross-domain matched: {'floor': [0], 'ceiling': [0], 'planned': [0, 0, 0]}
- base regressions (of 46): {'floor': [[]], 'ceiling': [[]], 'planned': [[], [], []]}
- shape vs behaviour: {'floor': [{'untagged': 2}], 'ceiling': [{'untagged': 13}], 'planned': [{'untagged': 10}, {'untagged': 8}, {'untagged': 8}]}
- surfaced vs matched (planned): [{'surfaced_new_domain': 10, 'matched_new_domain': 10}, {'surfaced_new_domain': 10, 'matched_new_domain': 8}, {'surfaced_new_domain': 10, 'matched_new_domain': 8}]
- flips between scoring runs: {'floor': [[]], 'ceiling': [[]], 'planned': [[], [], []]}; infrastructure failures: [[], [], [], [], []]
- turns {'floor': [12], 'ceiling': [12], 'planned': [18, 15, 9]}; hit budget []; aborted []; missing cost []
- cost $5.57, wall 2146.9s, load (unit, before, after) [('gate:budget', 4.78, 2.88), ('floor:budget:1', 2.88, 2.59), ('ceiling:budget:1', 2.59, 2.81), ('planned:budget:1', 2.81, 3.32), ('planned:budget:2', 3.32, 2.73), ('planned:budget:3', 2.73, 2.07)]

## Additivity

- all3 planned (mean) None vs the three singles' planned means summed 26.01; difference None
- new-domain decisions only; cross-domain (X) decisions are reported apart
