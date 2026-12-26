# HI1 harness

Spec: `queue/tests/160-HI1.md`. Five ways of passing one person's requirements to a builder, three
builds each, every build marked twice against the person's checks.

Every command that calls a model needs the ledger variables:

```sh
export BENCH_EXP=HI1 BENCH_CAP=80
```

The ledger and the cap are `harness/ch2/common.py`'s. Each session holds its whole budget before it
starts and settles what it cost. A session that would pass the cap is not started.

Builder, marker and bank matcher are `claude-sonnet-5-6`, effort `medium`.

## Test the harness (free)

```sh
python3 harness/hi1/test_hi1.py
```

No model is called. Nothing is written to the real ledger.

## Build

```sh
python3 harness/hi1/build.py --arm telling --repeat 1 \
    --core <core description file> --input <the arm's text> --out <run folder>
```

- Arms: `bare`, `telling`, `corrected-spec`, `records`, `ask`.
- `bare` and `ask` take no `--input`. The other three need one.
- `--budget` is dollars for the whole build. Default 4.
- The builder works in a new folder under `$BENCH_WORK/HI1` (default `~/planning-bench-work/HI1`).
  The script stops if that folder is inside this repository, or under a git checkout or a `CLAUDE.md`.
- The builder gets `REQUEST.md`: the core description, then the arm's text. It gets nothing else.
- The prompt is the same for every arm but one sentence: `ask` may ask, the others may not.
- The builder has no network and cannot install anything. That is the bench's sandbox
  (`harness/sandbox-settings.json`), and the prompt says so.

The run folder gets:

- `build.json`: arm, repeat, model, prompt, hashes of the inputs, cost, wall time, the work folder.
- `sessions/`: one record per builder session, with its environment block.
- `files.txt`: every file in the finished work folder, with sizes.
- `build-history.txt`: the work folder's commits, one per session.

The arm's text is not copied into the run folder. Only its hash and size are.
A run folder that already holds `build.json` is refused. A run is never rewritten.

## The `ask` arm

The live build, with the person at the keyboard:

```sh
python3 harness/hi1/build.py --arm ask --repeat 1 --core <core> --out <run folder> \
    --bank <bank.jsonl> --live
```

A replay:

```sh
python3 harness/hi1/build.py --arm ask --repeat 2 --core <core> --out <run folder> --bank <bank.jsonl>
```

How a question travels:

1. The builder writes one question to `QUESTION.md` in its work folder and stops.
2. On a replay, one cheap call with no tools asks whether a banked question asks the same thing.
   If one does, its answer is used. The person is not interrupted.
3. Otherwise the question is added to `pending-questions.md` in the run folder and printed, with a bell.
4. The person writes the answer to `answers/Q<n>.md` in the run folder. The script looks every 2 seconds.
5. The answer is added to `ANSWERS.md` in the work folder, and the same session is resumed.

`--live`: the bank must be empty or missing. No lookup is made. Every question and answer is added to it.

On a replay the bank file is not changed, unless `--grow-bank` is given. A question that matches an
answer the person gave earlier in the same replay reuses that answer; it is not counted as "from the bank".

The bank is JSONL, one `{"question": ..., "answer": ...}` per line.

Logs in the run folder:

- `ask-log.jsonl`: every question, whether the bank answered it, whether it interrupted the person, the
  wait, and timestamps. The answer appears as a hash only.
- `ask-log.private.jsonl`: the same rows with the answers. **Keep this out of commits** until the
  person has read their answers over. The bank and `answers/` hold the same words.
- `match-calls.json`: the matcher's calls and costs.

`build.json` adds: `questions`, `from_bank`, `interruptions`, `person_wait_seconds`, `not_in_bank_share`.

The wait is counted from the moment the question is posted until the answer file stops changing. That is
the upper limit of the person's attention, not a measure of it. The build stops asking once the waits
add up to `--attention-limit-min` (default 60, the spec's stop rule), or after `--max-questions` (60).

## Mark

```sh
python3 harness/hi1/mark.py --build <work folder> --checks <checks file> \
    --out <run folder>/marks-1.json --marker-id 1
python3 harness/hi1/mark.py --build <work folder> --checks <checks file> \
    --out <run folder>/marks-2.json --marker-id 2
```

- `--build` is `work` in the build's `build.json`.
- The marker works in a temporary folder outside this repository. It holds `build/` (a copy, without
  history, `REQUEST.md`, `ANSWERS.md` or `QUESTION.md`) and `CHECKS.md`.
- The marker is not told the arm. The folder names do not carry it.
- The marker may write stand-ins for outside services. It may not change the build's code.
- The checks file is text with numbered lines (`12. ...`, `## Check 12`), or a JSON list of
  `{"check": n, "text": ...}`. The script prints how many checks it found: compare it with the list.
- `--budget` is dollars for one marking. Default 2.
- If checks are left unmarked, the same session is resumed once to finish them. A check still unmarked
  has `"pass": null`.

The output holds `marks`: `[{"check", "pass", "evidence"}]`, plus cost, wall time and the checks' hash.
The marks and the marker's session record quote the checks. Keep them where the checks are kept until
every build is marked.

## Score

```sh
python3 harness/hi1/score.py <folder of run folders> [--json out.json]
```

It reads `build.json`, `marks-1.json` and `marks-2.json` from each run folder. No model is called.
It prints:

- per build: checks passed under each marker, their mean (the build's fit), checks both passed, checks
  the markers differ on, cost, wall time, questions and interruptions;
- per arm: mean fit over its builds, lowest, highest, and gap closed against `bare` and the top arm;
- Krippendorff's alpha (nominal, two markers) over every check both markers marked, with a warning
  below 0.667.

An unmarked check counts as not passed for fit and is left out of alpha. A build marked once has no fit yet.

It does not know the person's minutes per arm. Gap closed per minute is worked out by hand from the
sitting times.
