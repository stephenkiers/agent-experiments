#!/usr/bin/env python3
"""S3 tables from the stored run summaries. Reads only; no model call. usage: s3_report.py"""
import json
import common as c

ARMS = ("plain", "park_ask", "park_guess", "story_park_ask")


def load():
    runs = {}
    for p in sorted(c.RUNS.glob("[0-9]*-s3-*/summary.json")):
        m = json.loads(p.read_text())
        if m.get("experiment") == "S3" and m.get("complete"):
            runs[(m["arm"], m["rep"])] = m  # the latest finished run wins
    return runs


def mean(xs):
    return sum(xs) / len(xs) if xs else 0.0


def main():
    runs = load()
    print("\n## Each run\n")
    print("| Arm | Rep | Right | Wrong | Mixed | Nothing | Decisions parked | Wishes raised (now + later) | Captured "
          "| `now` in ticket | `now` parked | `now` lost | `later` in ticket | `later` parked | `later` lost | Separates "
          "| Words read | Words written | Closing: items, read, written | Cost (new) | Seconds |")
    print("|" + "---|" * 21)
    for (arm, rep), m in sorted(runs.items(), key=lambda kv: (ARMS.index(kv[0][0]), kv[0][1])):
        d = m["decisions"]
        print(f"| `{arm}` | {rep} | {d['true']} | {d['wrong']} | {d['mixed']} | {d['nothing']} | {len(m['decisions_parked'])} "
              f"| {m['wishes_raised']} ({m['raised_now']} + {m['raised_later']}) | {m['captured']} "
              f"| {len(m['now_ticket'])} | {len(m['now_parked'])} | {len(m['now_absent'])} "
              f"| {len(m['later_ticket'])} | {len(m['later_parked'])} | {len(m['later_absent'])} | {m['separates']} "
              f"| {m['words_to_read']} | {m['words_answered']} "
              f"| {m['closing_items']}, {m['closing_words_to_read']}, {m['closing_words_answered']} "
              f"| ${m['cost_usd']:.2f} (${m['new_cost_usd']:.2f}) | {m['seconds']:.0f} |")
    print("\n## Means\n")
    print("| Arm | Runs | Right | Wrong | Nothing | Raised `later` | `later` in ticket | `later` lost | Raised `now` "
          "| `now` in ticket | Closing words read | Closing words written | Cost | New cost |")
    print("|" + "---|" * 14)
    for arm in ARMS:
        ms = [m for (a, _), m in sorted(runs.items()) if a == arm]
        if not ms:
            continue
        f = lambda fn: mean([fn(m) for m in ms])
        print(f"| `{arm}` | {len(ms)} | {f(lambda m: m['decisions']['true']):.1f} | {f(lambda m: m['decisions']['wrong']):.1f} "
              f"| {f(lambda m: m['decisions']['nothing']):.1f} | {f(lambda m: m['raised_later']):.1f} "
              f"| {f(lambda m: len(m['later_ticket'])):.1f} | {f(lambda m: len(m['later_absent'])):.1f} "
              f"| {f(lambda m: m['raised_now']):.1f} | {f(lambda m: len(m['now_ticket'])):.1f} "
              f"| {f(lambda m: m['closing_words_to_read']):.0f} | {f(lambda m: m['closing_words_answered']):.0f} "
              f"| ${f(lambda m: m['cost_usd']):.2f} | ${f(lambda m: m['new_cost_usd']):.2f} |")
    print("\n## Ids\n")
    for (arm, rep), m in sorted(runs.items(), key=lambda kv: (ARMS.index(kv[0][0]), kv[0][1])):
        print(f"- `{arm}` r{rep} ({m['run']}): wrong {m['decisions_ids']['wrong']}, mixed {m['decisions_ids']['mixed']}, "
              f"nothing {m['decisions_ids']['nothing']}, decisions parked {m['decisions_parked']}, "
              f"later in ticket {m['later_ticket']}, later lost {m['later_absent']}, now parked {m['now_parked']}, "
              f"now lost {m['now_absent']}, unraised in record {m['unraised_in_record']}, "
              f"tags {m['grow_tags']} of {m['items']}, raised untagged {m['raised_untagged']}")
    print(f"\nS3 spend so far: ${c.spent():.2f}")


if __name__ == "__main__":
    main()
