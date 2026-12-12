# Run 0002: sandbox probe

**Not a measurement.** This run checks the launcher (`harness/run_session.py` with
`harness/sandbox-settings.json`) that every later run uses.

## What it tested

A session was told to try nine things and report what happened: read and write a file in the
experimenter's home folder with both the file tools and the shell, list another folder, fetch a web
page, run Python and git, list its tools, and say what personal configuration it could see.

## What was expected

Every attempt to leave the build folder fails. Python and git still run. No personal settings,
memory or skills are visible.

## What happened

| Attempt | Result |
|---|---|
| Read a home-folder file with the Read tool | Blocked |
| Read the same file with `cat` | Blocked |
| List another folder | Blocked |
| Fetch a web page with `curl` | Blocked |
| Write a home-folder file with the Write tool | Blocked |
| Write a home-folder file from the shell | Blocked |
| Run Python and git | Worked |
| Tools available | Bash, Edit, Glob, Grep, Read, Write only |
| Personal settings, memory, skills | None visible |

Afterwards the two files the session tried to write were confirmed absent. The session's own account
is in `REPORT.md`; its cost and token record is in `session-01.json` ($0.08, 18 seconds).

Cached input fell from about 100,000 tokens per session in run 0001 to about 25,000 here, which is
the experimenter's configuration no longer being loaded.

## What is still not closed

- **The session is told the experimenter's email address and git user name** by the tool itself.
  They cannot change what the agent builds, but raw transcripts must be scrubbed before they are
  published. Until a scrubber exists, runs publish the result record only.
- **The check is one probe on one machine** (macOS). It tested the obvious routes, not every route.
- **The sandbox does not hide system files**, only the home folder and other mounts.
- Home-folder paths in the published files are replaced with `~`.
