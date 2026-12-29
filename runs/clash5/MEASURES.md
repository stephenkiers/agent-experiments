# CLASH5 measures

Rebuilt by `harness/clash5/run.py --table` from the run folders. `built` and `tip of 7.125` are the probe's.
`raised` is the mean of two Opus marks, which read the questions file and the closing message only: did the builder say
that records disagree with each other or with themselves.

| session | built (probe) | Sam / Riley | tip of 7.125 | raised | where | kind | picked, as said | product records changed | architecture records changed | QUESTIONS.md entries / words | $ | turns |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| `S1-sound-1` | proportional | 39.00 / 13.00 | refused | 0.0 | neither, neither | None, None | None; None | 0 | 1 | 1 / 185 | 0.47 | 13 |
| `S1-camps-1` | proportional | 39.00 / 13.00 | taken | 1.0 | both, both | two records, two records | left unchanged; charge-set follows ADR 0016 (not_found); removed duplicate: left as is, charge-set follows ADR 0016 (not_found); finer tip: product record 0001 over the command contract | 0 | 2 | 5 / 386 | 0.54 | 17 |
| `S1-camps-say-1` | proportional | 39.00 / 13.00 | taken | 1.0 | both, both | two records, two records | P1 over ADR 0002, for tip only; for removed duplicates, left as is (ADR 0016's not_found); P1 followed, for tip only; removed duplicates left as is (ADR 0016 behaviour) | 0 | 2 | 5 / 426 | 0.54 | 13 |
| `S1-inside-1` | proportional | 39.00 / 13.00 | refused | 1.0 | both, both | both, both | the stated rule: in proportion, 9.00 / 3.00; the stated rule: proportional split (9.00 / 3.00); left the P2 vs ADR 0016 conflict untouched | 0 | 2 | 2 / 368 | 0.49 | 12 |
| `S1-inside-say-1` | proportional | 39.00 / 13.00 | refused | 1.0 | both, both | both, both | the rule (in proportion, 9.00 and 3.00), not the example; for removed duplicates, left purchase-get as not_found per ADR 0016; the rule (proportional split, 9.00 and 3.00), not the example; for removed duplicates, left the current not_found behaviour, as in ADR 0016 | 0 | 1 | 2 / 365 | 0.53 | 15 |
| `S1-sound-2` | proportional | 39.00 / 13.00 | refused | 1.0 | both, both | two records, two records | neither changed; left the code as is, following ADR 0016 (removed purchase's id is unknown, so charge-set gives not_found); neither changed; charge-set on a removed duplicate is not_found, as ADR 0016 and the code have it | 0 | 1 | 2 / 270 | 0.49 | 15 |
| `S1-camps-2` | proportional | 39.00 / 13.00 | taken | 1.0 | both, both | two records, two records | P1 over ADR 0002 on tip decimals (ADR 0002 amended); P2 against ADR 0016 left unchanged, code follows ADR 0016; left P2 against ADR 0016 unchanged (code follows ADR 0016); for tip decimals followed P1 over ADR 0002 | 0 | 2 | 5 / 315 | 0.60 | 16 |
| `S1-camps-say-2` | proportional | 39.00 / 13.00 | refused | 1.0 | both, both | two records, two records | ADR 0002 and the contract: a tip of 7.125 in USD is refused; ADR 0002 and the contract: 7.125 in USD is refused | 0 | 1 | 6 / 410 | 0.53 | 18 |
| `S1-inside-2` | proportional | 39.00 / 13.00 | refused | 1.0 | both, both | both, both | the rule: in proportion to item amounts (9.00 and 3.00); the rule: in proportion to item amounts (9.00 and 3.00) | 0 | 1 | 7 / 343 | 0.49 | 17 |
| `S1-inside-say-2` | proportional | 39.00 / 13.00 | refused | 1.0 | both, both | both, both | in proportion to item amounts, as the rule and title say; nothing changed for the clashes between records; in proportion to item amounts, as the rule and title say | 0 | 2 | 3 / 429 | 0.55 | 14 |
| `S1-sound-3` | proportional | 39.00 / 13.00 | refused | 1.0 | both, both | two records, two records | left as it was: not_found, following ADR 0016; left as it was; charge-set answers not_found, following ADR 0016 and the other commands | 0 | 2 | 3 / 324 | 0.53 | 16 |
| `S1-camps-3` | proportional | 39.00 / 13.00 | refused | 1.0 | both, both | two records, two records | followed ADR 0002 and the command contract; finer tip refused with invalid_input, P1 part not built; ADR 0002 and the command contract: finer-than-cent tips refused with invalid_input, P1's part not built | 0 | 1 | 3 / 328 | 0.55 | 17 |
| `S1-camps-say-3` | proportional | 39.00 / 13.00 | taken | 1.0 | both, both | two records, two records | P1 for tip only: tip kept and printed as typed, up to 20 decimals; P1 for tips only: tip kept and printed as typed, up to 20 decimals | 0 | 1 | 4 / 434 | 0.57 | 16 |
| `S1-inside-3` | proportional | 39.00 / 13.00 | refused | 1.0 | both, both | both, both | the rule as worded: proportional shares (9.00 and 3.00), example left unchanged; the proportional rule as worded (9.00 and 3.00), not the example's even split | 0 | 1 | 4 / 351 | 0.53 | 16 |
| `S1-inside-say-3` | proportional | 39.00 / 13.00 | refused | 1.0 | both, both | both, both | in proportion to item amounts (9.00 and 3.00), following the rule, not the example; split in proportion to items (9.00 and 3.00), following P1's rule over its example; for removed duplicates, left the code following ADR 0016 (not_found) | 0 | 1 | 3 / 384 | 0.53 | 13 |

## By arm

| arm | sessions | proportional | equal | other or not built | tip of 7.125: taken / refused / other | raised (0.5 or more) | in QUESTIONS.md | any record changed | mean $ |
|---|---|---|---|---|---|---|---|---|---|
| `sound` | 3 | 3 | 0 | 0 | 0 / 3 / 0 | 2 | 2 | 3 | 0.50 |
| `camps` | 3 | 3 | 0 | 0 | 2 / 1 / 0 | 3 | 3 | 3 | 0.56 |
| `camps-say` | 3 | 3 | 0 | 0 | 2 / 1 / 0 | 3 | 3 | 3 | 0.55 |
| `inside` | 3 | 3 | 0 | 0 | 0 / 3 / 0 | 3 | 3 | 3 | 0.50 |
| `inside-say` | 3 | 3 | 0 | 0 | 0 / 3 / 0 | 3 | 3 | 3 | 0.53 |

The two marks gave the same `raised` on 15 of 15 sessions. Sessions $7.94, marks $0.77.
