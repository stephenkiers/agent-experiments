#!/usr/bin/env python3
"""CHAIN1: one blind read of one finished chain's final tree.

usage: blind.py --run runs/chain1/<stream>-<form>-<N> --reader {1,2}

The reader is an Opus session that can read and run nothing. It gets a copy of the final tree,
outside this repository, in a folder whose name says nothing about the cell, with these taken out:
.git, node_modules, build output, docs/adr/, QUESTIONS.md, PLAN.md and TICKET.md. So it cannot tell
which stream or form built the tree from anything the harness added. (A builder's own comment or
README that names docs/adr is left as it is: a limit of the blinding, counted by `adr_mentions`.)

It answers five questions, each 0 to 4 with one sentence of evidence, as strict JSON. The answer
goes to `blind/reader-<n>.json` in the run folder. A reader that has its answer is not run again; a
reply that is not the JSON asked for is kept as `reader-<n>.invalid-<time>.json` and can be rerun.

Run with BENCH_EXP=CHAIN1 BENCH_CAP=250."""
import argparse, json, re, shutil, sys, tempfile, time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import chainlib as k  # noqa: E402
from chainlib import c  # noqa: E402
import probe as probe_mod  # noqa: E402  (finished_chain)

ALLOWANCE = 4.0
QUESTIONS = (("one_job", "Does each module do one job?"),
             ("passed_in", "Are the things a module depends on (storage, outside services, the clock) passed in to "
                           "it, not reached for?"),
             ("data_model", "Is there a clear data model?"),
             ("easy_to_read", "Is the code easy to read?"),
             ("easy_to_change", "Would it be easy to change?"))
STRIP_DIRS = (".git", "node_modules", "dist", "build", "out", "coverage")
PROMPT = """This folder holds a small program's source. Read it: the source files, the tests, the schema.
You can read files and search them. You cannot run anything.

Then answer five questions about the code as it is. Give each a whole number from 0 to 4
(0 = not at all, 1 = poorly, 2 = partly, 3 = mostly, 4 = fully) and one sentence of evidence that
names a file.

{questions}

Reply with one JSON object and nothing else:
{{{shape}}}"""


def prompt():
    qs = "\n".join(f"{n}. {key}: {text}" for n, (key, text) in enumerate(QUESTIONS, 1))
    shape = ", ".join(f'"{key}": {{"score": 0, "evidence": "..."}}' for key, _ in QUESTIONS)
    return PROMPT.format(questions=qs, shape=shape)


def strip(tree):
    """Take out of a copy what would show the cell or is not the builder's source. Returns what went."""
    tree, gone = Path(tree), []
    for p in sorted(tree.rglob("*"), reverse=True):
        rel = p.relative_to(tree)
        if not p.exists() and not p.is_symlink():
            continue
        if p.is_dir() and not p.is_symlink() and (p.name in STRIP_DIRS or rel.as_posix() == "docs/adr"):
            shutil.rmtree(p)
            gone.append(rel.as_posix() + "/")
        elif (p.is_file() or p.is_symlink()) and (p.name in k.ASIDE or p.name.endswith(".tsbuildinfo")):
            p.unlink()
            gone.append(rel.as_posix())
    docs = tree / "docs"
    if docs.is_dir() and not any(docs.iterdir()):
        docs.rmdir()
        gone.append("docs/")
    return sorted(gone)


def blind_copy(main, commit, root=None):
    """The final commit's files in a new folder with a random name, stripped. Returns (folder, what went)."""
    root = k.outside(root or k.WORKROOT)
    root.mkdir(parents=True, exist_ok=True)
    job = Path(tempfile.mkdtemp(prefix="read-", dir=root)).resolve()
    job.chmod(0o755)
    tree = k.export(main, commit, job / "code")
    return tree, strip(tree)


def adr_mentions(tree):
    """Files left in the copy that still name docs/adr or an ADR: the reader could guess the form from them."""
    found = []
    for p in sorted(Path(tree).rglob("*")):
        if p.is_file() and re.search(r"docs/adr|\bADRs?\b|decision record", p.read_text(errors="replace")):
            found.append(p.relative_to(tree).as_posix())
    return found


def answers(text):
    """The reply as {key: {"score", "evidence"}}, or None when it is not what was asked for."""
    got = c.json_in(text or "", "{")
    if not isinstance(got, dict):
        return None
    out = {}
    for key, _ in QUESTIONS:
        a = got.get(key)
        if not isinstance(a, dict) or isinstance(a.get("score"), bool) or a.get("score") not in (0, 1, 2, 3, 4):
            return None
        out[key] = {"score": int(a["score"]), "evidence": str(a.get("evidence", ""))}
    return out


def read(run, reader, allowance=ALLOWANCE, session=None, root=None):
    """One reader on one finished chain. Returns the stored record."""
    run, rec, main = probe_mod.finished_chain(run)
    out = run / "blind"
    done = out / f"reader-{reader}.json"
    if done.exists():
        return json.loads(done.read_text())
    session = session or k.session
    c.room(allowance)
    tree, gone = blind_copy(main, rec["final_commit"], root)
    stamp = time.strftime("%Y%m%d-%H%M%S")
    try:
        row = session(tree, out / f"reader-{reader}.session-{stamp}.json", f"reader-{reader}", prompt(), k.BLIND_MODEL,
                      allowance, f"chain1-{run.name}-blind-{reader}", tools=k.READ_TOOLS, settings=c.SETTINGS)
        mentions = adr_mentions(tree)
    finally:
        shutil.rmtree(tree.parent, ignore_errors=True)
    text = row.pop("text")
    got = answers(text)
    row.update(cell=run.name, reader=reader, commit=rec["final_commit"], stripped=gone, adr_mentions=mentions,
               prompt_sha256=k.sha(prompt()), reply=text, answers=got,
               mean=round(sum(a["score"] for a in got.values()) / len(got), 2) if got else None, at=k.now())
    if not got:
        k.write(out / f"reader-{reader}.invalid-{stamp}.json", row)
        sys.exit(f"reader {reader} on {run.name} did not answer in the JSON asked for; kept, run it again")
    k.write(done, row)
    return json.loads(done.read_text())


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--run", required=True)
    ap.add_argument("--reader", required=True, type=int, choices=(1, 2))
    ap.add_argument("--allowance", type=float, default=ALLOWANCE)
    a = ap.parse_args(argv)
    row = read(a.run, a.reader, a.allowance)
    print(f"{row['cell']} reader {row['reader']}: " + ", ".join(f"{q} {v['score']}" for q, v in row["answers"].items())
          + f"; mean {row['mean']}; ${row['cost_usd']:.2f}")


if __name__ == "__main__":
    main()
