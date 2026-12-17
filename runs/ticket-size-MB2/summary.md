# Ticket-size experiment MB2

Spent $7.4 of the $10 cap. Counts are absolute decisions matched (a majority of three scoring runs); the share is (planned - floor) / (ceiling - floor), unclamped, on new-domain decisions only.

## meals

- gate: passed; units: gate:meals=done, floor:meals:1=done, ceiling:meals:1=done, planned:meals:1=done
- new-domain matched: floor 1.0, ceiling 9.0, planned [7] (mean 7.0); share 0.75; per run [0.75]
- cross-domain matched: {'floor': [0], 'ceiling': [0], 'planned': [0]}
- base regressions (of 46): {'floor': [[]], 'ceiling': [[]], 'planned': [[]]}
- shape vs behaviour: {'floor': [{'untagged': 1}], 'ceiling': [{'untagged': 9}], 'planned': [{'untagged': 7}]}
- surfaced vs matched (planned): [{'surfaced_new_domain': 10, 'matched_new_domain': 7}]
- flips between scoring runs: {'floor': [[]], 'ceiling': [[]], 'planned': [[]]}; infrastructure failures: [[], [], []]
- turns {'floor': [12], 'ceiling': [11], 'planned': [11]}; hit budget []; aborted []; missing cost []
- cost $3.18, wall 1378.2s, load (unit, before, after) [('gate:meals', 3.78, 3.95), ('floor:meals:1', 5.6, 4.04), ('ceiling:meals:1', 4.04, 12.53), ('planned:meals:1', 12.53, 6.8)]

## budget

- gate: passed; units: gate:budget=done, floor:budget:1=done, ceiling:budget:1=done, planned:budget:1=done
- new-domain matched: floor 2.0, ceiling 13.0, planned [8] (mean 8.0); share 0.545; per run [0.545]
- cross-domain matched: {'floor': [0], 'ceiling': [0], 'planned': [0]}
- base regressions (of 46): {'floor': [[]], 'ceiling': [[]], 'planned': [[]]}
- shape vs behaviour: {'floor': [{'untagged': 2}], 'ceiling': [{'untagged': 13}], 'planned': [{'untagged': 8}]}
- surfaced vs matched (planned): [{'surfaced_new_domain': 10, 'matched_new_domain': 8}]
- flips between scoring runs: {'floor': [[]], 'ceiling': [[]], 'planned': [[]]}; infrastructure failures: [[], [], []]
- turns {'floor': [10], 'ceiling': [9], 'planned': [16]}; hit budget []; aborted []; missing cost []
- cost $2.79, wall 1168.5s, load (unit, before, after) [('gate:budget', 3.95, 5.6), ('floor:budget:1', 6.8, 4.63), ('ceiling:budget:1', 4.63, 5.83), ('planned:budget:1', 5.83, 4.22)]

## Additivity

- all3 planned (mean) None vs the three singles' planned means summed None; difference None
- new-domain decisions only; cross-domain (X) decisions are reported apart
