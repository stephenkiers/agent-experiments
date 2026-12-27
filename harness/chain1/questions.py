#!/usr/bin/env python3
"""CHAIN1: every question a builder parked, in one file for the owner to read. No model is called.

usage: questions.py [runs/chain1] [--out FILE.md]     (default: <runs>/QUESTIONS-PARKED.md)

Each session's QUESTIONS.md was moved out of its tree into its session folder (and the probe's into
`probe/`). This gathers them under the chain and the ticket they were parked on. Entries are cut by
shape (headings, else list items), so a count can be off where a builder mixed shapes; the text is
whole either way."""
import argparse, re, sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import chainlib as k  # noqa: E402


def gather(runs):
    """[(chain folder name, session label, [entries])] for every parked file, in folder order."""
    out = []
    for chain in sorted(p for p in Path(runs).iterdir() if (p / "chain.json").exists()) if Path(runs).is_dir() else []:
        found = sorted((chain / "sessions").glob("[0-9][0-9]-*/QUESTIONS.md")) + sorted(chain.glob("probe/QUESTIONS.md"))
        for f in found:
            label = re.sub(r"^\d+-", "", f.parent.name)
            entries = k.question_entries(f.read_text(errors="replace"))
            if entries:
                out.append((chain.name, label, entries))
    return out


def report(runs):
    got = gather(runs)
    total = sum(len(e) for _, _, e in got)
    lines = ["# CHAIN1: questions parked", "",
             f"{total} entr{'y' if total == 1 else 'ies'} from {len(got)} session(s). Nobody answered them during the "
             "work; each says what the builder decided.", ""]
    chain = None
    for name, label, entries in got:
        if name != chain:
            lines += [f"## {name}", ""]
            chain = name
        lines += [f"### {name}, {label} ({len(entries)})", ""]
        for e in entries:
            # a builder's own headings are pushed down so they sit under this file's
            lines += [re.sub(r"^(#+)\s", lambda m: "#" * min(6, len(m.group(1)) + 3) + " ", e, flags=re.M), ""]
    return k.tilde("\n".join(lines))


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("runs", nargs="?", default=str(k.RUNS))
    ap.add_argument("--out")
    a = ap.parse_args(argv)
    out = Path(a.out) if a.out else Path(a.runs) / "QUESTIONS-PARKED.md"
    out.write_text(report(a.runs))
    print(f"wrote {k.tilde(str(out))}")


if __name__ == "__main__":
    main()
