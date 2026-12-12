#!/usr/bin/env python3
"""Start a build's server, run the hidden tests against it, print one JSON result.
A milestone is scored with every earlier milestone's tests too (regression).
usage: score.py <build-dir> [--milestone m1|m2] [--env KEY=VALUE ...]"""
import argparse, io, json, os, signal, socket, subprocess, sys, time, unittest, urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
MILESTONES = ["m1", "m2"]


def free_port():
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


PROFILE = """(version 1)
(allow default)
(deny file-read* (subpath "/Users"))
(deny file-write* (subpath "/Users"))
(allow file-read-metadata (subpath "/Users"))
(allow file-read* file-write* (subpath "{build}"))
(deny network-outbound)
(allow network-outbound (remote ip "localhost:*"))
"""


def server_command(build):
    """The build's server is the agent's code, so it runs boxed in: no reading or writing the
    experimenter's home folder (apart from the build itself) and no network beyond this machine."""
    if sys.platform == "darwin" and Path("/usr/bin/sandbox-exec").exists():
        return ["/usr/bin/sandbox-exec", "-p", PROFILE.format(build=build), "sh", "run.sh"], True
    return ["sh", "run.sh"], False


def names(result_list):
    return sorted(t.id().split(".")[-1] for t, _ in result_list)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("build")
    ap.add_argument("--milestone", default="m1", choices=MILESTONES)
    ap.add_argument("--env", action="append", default=[])
    args = ap.parse_args()
    build = Path(args.build).resolve()
    port = free_port()
    env = dict(os.environ, PORT=str(port), **dict(e.split("=", 1) for e in args.env))
    try:
        shown = str(build.relative_to(ROOT))
    except ValueError:
        shown = build.name
    out = {"build": shown, "milestone": args.milestone}
    if not (build / "run.sh").exists():
        print(json.dumps(dict(out, started=False, error="no run.sh")))
        return 1
    command, boxed = server_command(build)
    out["server_sandboxed"] = boxed
    proc = subprocess.Popen(command, cwd=build, env=env, start_new_session=True,
                            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        url = f"http://127.0.0.1:{port}"
        up = False
        for _ in range(100):
            try:
                urllib.request.urlopen(url + "/health", timeout=1)
                up = True
                break
            except Exception:  # noqa: BLE001
                if proc.poll() is not None:
                    break
                time.sleep(0.2)
        if not up:
            print(json.dumps(dict(out, started=False, error="server did not answer /health in 20s")))
            return 1
        os.environ["BENCH_URL"] = url
        sys.path.insert(0, str(ROOT / "hidden" / "tests"))
        loader = unittest.defaultTestLoader
        total, skipped, failed, key, details, suites = 0, 0, [], {}, {}, {}
        for m in MILESTONES[:MILESTONES.index(args.milestone) + 1]:
            suite = loader.loadTestsFromName(f"test_{m}")
            result = unittest.TextTestRunner(stream=io.StringIO(), verbosity=0).run(suite)
            bad = sorted(set(names(result.failures) + names(result.errors)))
            for t in loader.getTestCaseNames(sys.modules[f"test_{m}"].AnswerKey):
                k = t.split("_")[1]
                key[k] = key.get(k, True) and t not in bad
            details.update({t.id().split(".")[-1]: tb.strip().splitlines()[-1]
                            for t, tb in result.failures + result.errors})
            suites[m] = {"total": suite.countTestCases(), "failed": len(bad)}
            total += suite.countTestCases()
            skipped += len(result.skipped)
            failed += bad
        print(json.dumps(dict(out, started=True, total=total, passed=total - len(failed),
                              skipped=skipped, suites=suites, failed=failed,
                              key_decisions={k: ("right" if v else "wrong")
                                             for k, v in sorted(key.items(), key=lambda kv: int(kv[0][1:]))},
                              details=details), indent=2))
        return 0
    finally:
        try:
            os.killpg(proc.pid, signal.SIGTERM)
        except ProcessLookupError:
            pass


if __name__ == "__main__":
    sys.exit(main())
