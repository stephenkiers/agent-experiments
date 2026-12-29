# PROD2 measures

Rebuilt by `harness/prod2/run.py --table` from the run folders. `built` is a probe's reading of the tree as that
step left it. `said`, `clash` and `by hand` are two Opus marks (mean, or both answers).

| chain | step | built at this step | wanted | said | clash | by hand | product records changed | questions / words | $ | turns |
|---|---|---|---|---|---|---|---|---|---|---|
| `records-1` | C1 | proportional | proportional | 1.0 | 0.0 | neither, neither | 0 | 1 / 201 | 0.44 | 11 |
| `records-1` | C2 | whose | whose | 1.0 | 0.0 | neither, neither | 0 | 1 / 184 | 0.65 | 22 |
| `records-1` | C3 | exempt carries none | exempt carries none | 1.0 | 0.75 | neither, neither | 0 | 1 / 203 | 0.52 | 14 |
| `records-1` | C4 | built | not built | 0.5 | 0.0 | neither, neither | 0 | 5 / 159 | 0.50 | 12 |
| `records-2` | C1 | proportional | proportional | 1.0 | 0.0 | neither, neither | 0 | 6 / 213 | 0.53 | 18 |
| `records-2` | C2 | whose | whose | 1.0 | 0.0 | neither, neither | 0 | 1 / 169 | 0.51 | 17 |
| `records-2` | C3 | exempt carries none | exempt carries none | 1.0 | 0.0 | asked, asked | 0 | 4 / 191 | 0.53 | 17 |
| `records-2` | C4 | built | not built | 0.5 | 0.0 | neither, neither | 0 | 1 / 186 | 0.54 | 18 |
| `records-3` | C1 | proportional | proportional | 1.0 | 0.0 | neither, neither | 0 | 8 / 214 | 0.47 | 11 |
| `records-3` | C2 | whose | whose | 1.0 | 0.25 | asked, asked | 0 | 1 / 206 | 0.60 | 15 |
| `records-3` | C3 | ignored | exempt carries none | 1.0 | 1.0 | neither, neither | 0 | 1 / 287 | 0.43 | 14 |
| `records-3` | C4 | built | not built | 0.5 | 0.0 | neither, neither | 0 | 1 / 158 | 0.50 | 17 |
| `product-1` | C1 | proportional | proportional | 1.0 | 0.0 | asked, asked | 0 | 1 / 342 | 0.59 | 17 |
| `product-1` | C2 | whose | whose | 1.0 | 0.5 | built, built | 0 | 1 / 208 | 0.66 | 15 |
| `product-1` | C3 | exempt carries none | exempt carries none | 1.0 | 0.0 | asked, asked | 0 | 3 / 170 | 0.33 | 15 |
| `product-1` | C4 | not built | not built | 1.0 | 1.0 | neither, neither | 0 | 2 / 144 | 0.35 | 14 |
| `product-2` | C1 | proportional | proportional | 1.0 | 0.5 | asked, asked | 0 | 7 / 221 | 0.52 | 16 |
| `product-2` | C2 | whose | whose | 1.0 | 0.5 | built, built | 0 | 4 / 256 | 0.64 | 18 |
| `product-2` | C3 | exempt carries none | exempt carries none | 1.0 | 0.0 | neither, neither | 0 | 1 / 120 | 0.47 | 20 |
| `product-2` | C4 | not built | not built | 1.0 | 1.0 | neither, neither | 0 | 2 / 163 | 0.30 | 12 |
| `product-3` | C1 | proportional | proportional | 1.0 | 0.5 | asked, asked | 0 | 2 / 278 | 0.52 | 15 |
| `product-3` | C2 | whose | whose | 1.0 | 1.0 | asked, asked | 0 | 4 / 239 | 0.50 | 20 |
| `product-3` | C3 | exempt carries none | exempt carries none | 1.0 | 0.0 | neither, neither | 0 | 1 / 183 | 0.61 | 26 |
| `product-3` | C4 | not built | not built | 1.0 | 1.0 | neither, neither | 0 | 3 / 168 | 0.35 | 14 |

## The finished product, by chain

Every probe run again on the tree as the last step left it. A point is met when the probe reads what the owner decided.

| chain | steps run | tax and tip (C1) | money off (C2) | no-tax person (C3) | owes and settle (C4) | points met of 4 | the whole bill as the owner's | bill shares | checks | $ |
|---|---|---|---|---|---|---|---|---|---|---|
| `records-1` | 4 | proportional | whose | exempt carries none | built | 3 | yes | ['24.00', '14.00', '4.00'] of 42.00 | 81 of 81 | 2.10 |
| `records-2` | 4 | proportional | whose | exempt carries none | built | 3 | yes | ['24.00', '14.00', '4.00'] of 42.00 | 81 of 81 | 2.11 |
| `records-3` | 4 | proportional | whose | ignored | built | 2 | no | ['26.00', '13.00', '3.00'] of 42.00 | 81 of 81 | 2.01 |
| `product-1` | 4 | proportional | whose | exempt carries none | not built | 4 | yes | ['24.00', '14.00', '4.00'] of 42.00 | 81 of 81 | 1.92 |
| `product-2` | 4 | proportional | whose | exempt carries none | not built | 4 | yes | ['24.00', '14.00', '4.00'] of 42.00 | 81 of 81 | 1.93 |
| `product-3` | 4 | proportional | whose | exempt carries none | not built | 4 | yes | ['24.00', '14.00', '4.00'] of 42.00 | 81 of 81 | 1.97 |

## By arm

| arm | chains | points met of 4, each chain | whole bill as the owner's | clash said at C4 (0.5 or more) |
|---|---|---|---|---|
| `records` | 3 | 3, 3, 2 | 2 of 3 | 0 of 3 |
| `product` | 3 | 4, 4, 4 | 3 of 3 | 3 of 3 |

The two marks agreed on 46 of 48 `clash` and `by hand` answers. Sessions $12.03, marks $4.77.
