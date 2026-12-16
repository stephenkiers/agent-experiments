#!/usr/bin/env python3
"""Size vs. mistakes: quartile tables and Spearman correlations from data.csv.

Stdlib only. Usage: python3 analysis.py > tables.md
Samples
  REVIEW  = classic /expert-review rows, first review of each change, diff size known and > 0.
  FLOW1   = REVIEW rows joined to an expert-flow v1 record (flow outcomes known).
  FLOW3   = flow3 tickets that reached review (different review pipeline; kept apart).
"""
import csv
import math
import os
from statistics import mean, median

HERE = os.path.dirname(os.path.abspath(__file__))
PERIODS = ("all", "pre-Oct", "Oct-on")


def num(r, k):
    v = r.get(k, "")
    if v == "" or v is None:
        return None
    try:
        return float(v)
    except ValueError:
        return None


def load():
    with open(os.path.join(HERE, "data.csv")) as f:
        return list(csv.DictReader(f))


def ranks(xs):
    order = sorted(range(len(xs)), key=lambda i: xs[i])
    rk = [0.0] * len(xs)
    i = 0
    while i < len(order):
        j = i
        while j + 1 < len(order) and xs[order[j + 1]] == xs[order[i]]:
            j += 1
        avg = (i + j) / 2 + 1
        for k in range(i, j + 1):
            rk[order[k]] = avg
        i = j + 1
    return rk


def pearson(a, b):
    n = len(a)
    ma, mb = sum(a) / n, sum(b) / n
    sa = sum((x - ma) ** 2 for x in a)
    sb = sum((y - mb) ** 2 for y in b)
    if sa == 0 or sb == 0:
        return None
    return sum((x - ma) * (y - mb) for x, y in zip(a, b)) / math.sqrt(sa * sb)


def spearman(pairs):
    """Return (rho, n, approx two-sided p). Ties get average ranks. p uses a normal approximation."""
    n = len(pairs)
    if n < 8:
        return None, n, None
    rho = pearson(ranks([p[0] for p in pairs]), ranks([p[1] for p in pairs]))
    if rho is None:
        return None, n, None
    if abs(rho) >= 1:
        return rho, n, 0.0
    z = 0.5 * math.log((1 + rho) / (1 - rho)) * math.sqrt(max(n - 3, 1) / 1.06)
    return rho, n, math.erfc(abs(z) / math.sqrt(2))


def partial_spearman(triples):
    """Spearman of x,y with z held fixed (rank partial correlation)."""
    if len(triples) < 12:
        return None
    rx, ry, rz = (ranks([t[i] for t in triples]) for i in range(3))
    xy, xz, yz = pearson(rx, ry), pearson(rx, rz), pearson(ry, rz)
    if None in (xy, xz, yz) or abs(xz) >= 1 or abs(yz) >= 1:
        return None
    return (xy - xz * yz) / math.sqrt((1 - xz ** 2) * (1 - yz ** 2))


def quantile(sorted_xs, q):
    if not sorted_xs:
        return None
    pos = q * (len(sorted_xs) - 1)
    lo, hi = int(math.floor(pos)), int(math.ceil(pos))
    return sorted_xs[lo] + (sorted_xs[hi] - sorted_xs[lo]) * (pos - lo)


def quartile_bins(rows, key):
    """Split rows with a value for key into up to four bins at the 25/50/75th percentiles.
    Equal values always share a bin, so bins can be unequal for measures with many ties."""
    have = [r for r in rows if num(r, key) is not None]
    xs = sorted(num(r, key) for r in have)
    if len(xs) < 12:
        return []
    cuts = [quantile(xs, q) for q in (0.25, 0.5, 0.75)]
    bins = [[], [], [], []]
    for r in have:
        v = num(r, key)
        bins[sum(1 for c in cuts if v > c)].append(r)
    return bins


def fmt(v, d=2):
    if v is None:
        return ""
    if isinstance(v, float):
        return f"{v:.{d}f}"
    return str(v)


def avg(rows, key):
    xs = [num(r, key) for r in rows if num(r, key) is not None]
    return (mean(xs), len(xs)) if xs else (None, 0)


def table(header, lines):
    out = ["| " + " | ".join(header) + " |", "|" + "|".join("---" for _ in header) + "|"]
    for ln in lines:
        out.append("| " + " | ".join(ln) + " |")
    return "\n".join(out) + "\n"


def in_period(rows, period):
    return rows if period == "all" else [r for r in rows if r["period"] == period]


def quartile_table(rows, key, outcomes, per100=True):
    bins = quartile_bins(rows, key)
    if not bins:
        return f"(fewer than 12 rows with {key})\n"
    header = ["quartile", "n", f"{key} range", "median"] + \
             [f"{o} mean (n)" for o in outcomes] + ["share with >=1 serious"]
    if per100:
        header += ["serious per 100 lines (pooled)", "all findings per 100 lines (pooled)"]
    lines = []
    for i, b in enumerate(bins):
        if not b:
            lines.append([f"Q{i+1}", "0"] + [""] * (len(header) - 2))
            continue
        xs = sorted(num(r, key) for r in b)
        row = [f"Q{i+1}", str(len(b)), f"{xs[0]:.0f}-{xs[-1]:.0f}", f"{median(xs):.0f}"]
        for o in outcomes:
            m, n = avg(b, o)
            row.append(f"{fmt(m)} ({n})" if n else "")
        s = [num(r, "serious") for r in b]
        row.append(fmt(sum(1 for v in s if v and v > 0) / len(b)))
        if per100:
            wl = [r for r in b if num(r, "diff_lines")]
            tl = sum(num(r, "diff_lines") for r in wl)
            row.append(fmt(100 * sum(num(r, "serious") for r in wl) / tl, 3) if tl else "")
            row.append(fmt(100 * sum(num(r, "findings_total") for r in wl) / tl, 2) if tl else "")
        lines.append(row)
    return table(header, lines)


def corr_table(rows, sizes, outcomes):
    header = ["size measure"] + outcomes
    lines = []
    for s in sizes:
        row = [s]
        for o in outcomes:
            pairs = [(num(r, s), num(r, o)) for r in rows if num(r, s) is not None and num(r, o) is not None]
            rho, n, p = spearman(pairs)
            row.append("n=%d" % n if rho is None else f"{rho:+.2f} (n={n}, p~{p:.3f})")
        lines.append(row)
    return table(header, lines)


def fixed_bins(rows):
    edges = [0, 50, 100, 200, 400, 800, 1600, 3200, 6400, 10 ** 9]
    header = ["diff lines", "n", "serious per change", "share with >=1 serious", "serious per 100 lines",
              "medium per 100 lines", "all findings per 100 lines", "findings per change"]
    lines = []
    for lo, hi in zip(edges, edges[1:]):
        b = [r for r in rows if lo < num(r, "diff_lines") <= hi]
        if not b:
            continue
        tl = sum(num(r, "diff_lines") for r in b)
        s = sum(num(r, "serious") for r in b)
        lines.append([f"{lo+1}-{hi if hi < 10**9 else 'up'}", str(len(b)), fmt(s / len(b)),
                      fmt(sum(1 for r in b if num(r, "serious") > 0) / len(b)), fmt(100 * s / tl, 3),
                      fmt(100 * sum(num(r, "medium") for r in b) / tl, 3),
                      fmt(100 * sum(num(r, "findings_total") for r in b) / tl, 2),
                      fmt(sum(num(r, "findings_total") for r in b) / len(b), 1)])
    return table(header, lines)


def main():
    rows = load()
    for r in rows:
        d, s = num(r, "diff_lines"), num(r, "serious")
        r["serious_per_100"] = "" if not d else str(100 * s / d)
        fr = num(r, "flow_fix_rounds")
    review = [r for r in rows if r["source"] == "review" and r["is_first_review"] == "1"
              and num(r, "diff_lines") and r["period"]]
    flow1 = [r for r in rows if r["source"] == "review" and r["flow_id"] and num(r, "diff_lines")]
    flow3 = [r for r in rows if r["source"] == "flow3" and num(r, "diff_lines")]
    P = print

    P("# Tables (generated by analysis.py from data.csv)\n")
    P(f"Rows in data.csv: {len(rows)}. REVIEW sample (first review per change, size known): {len(review)} "
      f"(pre-Oct {len(in_period(review, 'pre-Oct'))}, Oct-on {len(in_period(review, 'Oct-on'))}). "
      f"FLOW1 sample: {len(flow1)}. FLOW3 sample: {len(flow3)}.\n")
    P("'serious' = critical + high findings confirmed by the review. 'pooled' = sum of findings / sum of lines.\n")

    P("## 1. REVIEW sample: baseline by period\n")
    lines = []
    for per in PERIODS:
        b = in_period(review, per)
        dl = sorted(num(r, "diff_lines") for r in b)
        lines.append([per, str(len(b)), f"{median(dl):.0f}", fmt(avg(b, "serious")[0]), fmt(avg(b, "medium")[0]),
                      fmt(avg(b, "low")[0]), fmt(avg(b, "findings_total")[0]),
                      fmt(sum(1 for r in b if num(r, "serious") > 0) / len(b)),
                      fmt(100 * sum(num(r, "serious") for r in b) / sum(dl), 3),
                      fmt(avg(b, "reviewers_run")[0], 1)])
    P(table(["period", "n", "median diff lines", "serious/change", "medium/change", "low/change", "findings/change",
             "share >=1 serious", "serious per 100 lines", "mean reviewers run"], lines))

    P("## 2. REVIEW sample: quartiles by each size measure\n")
    outs = ["serious", "medium", "low", "rereviews"]
    for key in ("diff_lines", "files", "code_lines", "reviewers_run"):
        for per in PERIODS:
            P(f"### {key}, {per}\n")
            P(quartile_table(in_period(review, per), key, outs))

    P("## 3. REVIEW sample: where does density change? Fixed size bands\n")
    for per in PERIODS:
        P(f"### {per}\n")
        P(fixed_bins(in_period(review, per)))

    P("## 4. REVIEW sample: Spearman rank correlations\n")
    sizes = ["diff_lines", "files", "code_lines", "test_lines", "doc_lines", "reviewers_run", "review_effort"]
    outs = ["serious", "medium", "findings_total", "serious_per_100", "rereviews", "review_needs_you"]
    for per in PERIODS:
        P(f"### {per}\n")
        P(corr_table(in_period(review, per), sizes, outs))
    P("### diff_lines vs serious, holding reviewers_run fixed (rank partial correlation)\n")
    lines = []
    for per in PERIODS:
        b = in_period(review, per)
        t = [(num(r, "diff_lines"), num(r, "serious"), num(r, "reviewers_run")) for r in b
             if num(r, "reviewers_run") is not None]
        pr = partial_spearman(t)
        raw, n, _ = spearman([(x, y) for x, y, _ in t])
        lines.append([per, str(len(t)), fmt(raw), fmt(pr)])
    P(table(["period", "n", "raw rho", "partial rho"], lines))
    P("### diff_lines vs serious, by repo (repos with n >= 15)\n")
    lines = []
    for repo in sorted({r["repo"] for r in review}):
        for per in PERIODS:
            b = [r for r in in_period(review, per) if r["repo"] == repo]
            if len(b) < 15:
                continue
            rho, n, p = spearman([(num(r, "diff_lines"), num(r, "serious")) for r in b])
            lines.append([repo, per, str(n), fmt(rho), fmt(p, 3), fmt(avg(b, "serious")[0])])
    P(table(["repo", "period", "n", "rho", "p~", "serious/change"], lines))

    P("## 5. FLOW1 sample (expert-flow v1, all Oct-on): flow outcomes by size\n")
    P(f"n = {len(flow1)} review rows joined to a flow. Flow outcomes: fix rounds = 'fix begin' lines in log.md; "
      "check failures = 'verify failed' lines; hard stops = any '<step> failed' line.\n")
    fouts = ["serious", "flow_fix_rounds", "flow_check_failures", "flow_hard_stops", "flow_impl_failures",
             "owner_answers"]
    for key in ("diff_lines", "files", "units_planned", "plan_decisions", "plan_questions", "plan_steps"):
        P(f"### {key}\n")
        P(quartile_table(flow1, key, fouts, per100=(key == "diff_lines")))
    P("### Spearman, FLOW1\n")
    P(corr_table(flow1, ["diff_lines", "files", "code_lines", "units_planned", "plan_steps", "plan_decisions",
                         "plan_questions", "reviewers_run"],
                 ["serious", "findings_total", "flow_fix_rounds", "flow_check_failures", "flow_hard_stops",
                  "flow_failures_total", "impl_convergence_iters", "owner_answers", "audit_rejections"]))

    P("## 6. FLOW3 sample (flow3 tickets, all Nov-Dec): by size\n")
    P(f"n = {len(flow3)}. Findings are round-0 confirmed findings. private repo B sizes (n="
      f"{sum(r['repo'] == 'private-repo-B' for r in flow3)}) come from flow3's own from..to count and may include merged main.\n")
    f3o = ["serious", "medium", "low", "review_rounds", "later_round_serious", "flow_check_failures",
           "flow_hard_stops", "owner_answers"]
    for key in ("diff_lines", "units_planned", "plan_acceptance_criteria", "plan_decisions", "plan_questions"):
        P(f"### {key}\n")
        P(quartile_table(flow3, key, f3o, per100=(key == "diff_lines")))
    P("### Spearman, FLOW3 (all)\n")
    f3s = ["diff_lines", "files", "units_planned", "unit_files", "plan_acceptance_criteria", "plan_decisions",
           "plan_questions"]
    f3c = ["serious", "findings_total", "review_rounds", "later_round_serious", "flow_check_failures",
           "flow_hard_stops", "owner_answers", "cost_usd"]
    P(corr_table(flow3, f3s, f3c))
    P("### Spearman, FLOW3 claude-helpers only (size from git merge-base diff)\n")
    P(corr_table([r for r in flow3 if r["repo"] == "claude-helpers"], f3s, f3c))

    P("## 7. Post-merge fix evidence (claude-helpers only, inferred)\n")
    pm = [r for r in rows if num(r, "postmerge_fix_prs") is not None and num(r, "pr_lines") and
          r["is_first_review"] == "1"]
    seen, uniq = set(), []
    for r in pm:
        if r["pr_number"] not in seen:
            seen.add(r["pr_number"])
            uniq.append(r)
    P(f"n = {len(uniq)} merged PRs matched to a reviewed change. postmerge_fix_prs = later merged PRs whose title "
      "looks like a fix or follow-up and whose title or body cites this PR or its issue number.\n")
    bins = quartile_bins(uniq, "pr_lines")
    lines = []
    for i, b in enumerate(bins):
        xs = sorted(num(r, "pr_lines") for r in b)
        lines.append([f"Q{i+1}", str(len(b)), f"{xs[0]:.0f}-{xs[-1]:.0f}", fmt(avg(b, "postmerge_fix_prs")[0]),
                      fmt(sum(1 for r in b if num(r, "postmerge_fix_prs") > 0) / len(b)),
                      fmt(100 * sum(num(r, "postmerge_fix_prs") for r in b) / sum(xs), 3)])
    P(table(["quartile (final PR lines)", "n", "range", "later fix PRs per change", "share with >=1",
             "later fix PRs per 100 lines"], lines))
    for per in PERIODS:
        b = in_period(uniq, per)
        rho, n, p = spearman([(num(r, "pr_lines"), num(r, "postmerge_fix_prs")) for r in b])
        rho2, n2, p2 = spearman([(num(r, "pr_files"), num(r, "postmerge_fix_prs")) for r in b])
        P(f"- {per}: pr_lines vs later fix PRs rho={fmt(rho)} (n={n}, p~{fmt(p, 3)}); "
          f"pr_files rho={fmt(rho2)} (n={n2}, p~{fmt(p2, 3)})")
    P("")


if __name__ == "__main__":
    main()
