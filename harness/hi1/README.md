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
- `--sandbox closed` (the default): the builder has no network and cannot install anything. That is
  the bench's sandbox (`harness/sandbox-settings.json`). `--sandbox toolbox`: see "The toolbox sandbox".
- One more sentence of the prompt differs by sandbox, and is the same for every arm. Both name the
  stack (TypeScript on Node, Postgres). `closed` adds that nothing is installed and stand-ins must be
  written; `toolbox` points at `TOOLBOX.md`.

The run folder gets:

- `build.json`: arm, repeat, sandbox, model, prompt, hashes of the inputs, cost, wall time, the work
  folder. For `toolbox` also the template's hash, the package versions, the settings file's hash and
  the database's name (not its password).
- `sessions/`: one record per builder session, with its environment block.
- `files.txt`: every file in the finished work folder, with sizes.
- `build-history.txt`: the work folder's commits, one per session.

The arm's text is not copied into the run folder. Only its hash and size are.
A run folder that already holds `build.json` is refused. A run is never rewritten.

## The toolbox sandbox

For the sandbox pilot in the spec. Set up once, then pass `--sandbox toolbox` to `build.py` and `mark.py`:

```sh
python3 harness/hi1/toolbox.py prepare    # needs the network; builds the template
python3 harness/hi1/toolbox.py db-up      # one Postgres container, 127.0.0.1:55432 only
python3 harness/hi1/toolbox.py info       # versions, hash, size
python3 harness/hi1/toolbox.py db-new     # a fresh database; prints its connection string
python3 harness/hi1/toolbox.py db-down    # removes the container and every database in it
```

- The template is `$BENCH_WORK/HI1/toolbox-template`, outside this repository. It holds `package.json`,
  `package-lock.json`, `node_modules`, `.gitignore` (so the harness does not commit `node_modules`
  after each session) and `TOOLBOX.md`. The packages, pinned in `toolbox.py`: typescript 7.1.2,
  tsx 4.23.16, @types/node 24.19.5, pg 8.23.1, @types/pg 8.23.1, sharp 0.35.6.
- Each build gets its own copy of the template. A copy, never a link: an installer run through a
  linked `node_modules` empties the folder it points at. The script stops if it finds a link.
- Each build, and each marking, gets a fresh empty database with its own login, in `DATABASE_URL`.
  That login can connect to no other database, so one build or marker cannot read another's.
  A marker gets the build's own copy of the packages and `TOOLBOX.md` beside `CHECKS.md`.
- The container is `planning-bench-hi1-toolbox-pg`, from the `postgres:16` image already on the
  machine (it is never pulled), with no named volume. The script stops if it is not running.
- `files.txt` leaves `node_modules` out for a toolbox build; the template hash stands for it.

The settings file is `sandbox-settings-toolbox.json`. It differs from `harness/sandbox-settings.json`
in `sandbox.network` only, and `toolbox.py` stops if it differs in anything else:

- `"allowLocalPorts": [55432]` is added. A sandboxed command may connect to that one port on this
  machine. It may not listen, and no other local port opens.
- `"strictAllowlist": true` is left out. On CLI 2.1.358, `allowLocalPorts` does nothing while it is set.
  `allowedDomains` stays empty and the session cannot be prompted, so every other host is still refused.

Tried on CLI 2.1.358, macOS, 2026-12-26, inside a session: the database port connects; another local
Postgres port, listening on a port, `curl` and `npm install` are all refused. With the closed settings
file the database port is refused too. A new CLI version should be tried again before it is trusted.

Two things that do not work in either sandbox, found the same day: a program cannot listen on a port
(a service cannot be reached over HTTP, even by its own tests), and `npx tsx file.ts` fails because
it opens a local socket. `node --import tsx file.ts` works, and `TOOLBOX.md` says so.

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

Add `--sandbox toolbox` for a build that was made with it.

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
