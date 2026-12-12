#!/usr/bin/env python3
"""Start a build's server, run the hidden tests against it, print one JSON result.
A stage is scored with every earlier stage's tests too (regression).

The server runs in a throwaway copy of the build, so data it saves never reaches the build or the
next scoring. From milestone 3 on, tests may kill the server without warning and start it again on
the same saved data.

usage: score.py <build-dir> [--milestone m1|m2|m3|r01..r10] [--env KEY=VALUE ...]"""
import argparse, io, json, os, shutil, signal, socket, subprocess, sys, tempfile, time, unittest
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
MILESTONES = ["m1", "m2", "m3"] + [f"r{n:02d}" for n in range(1, 11)]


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
    experimenter's home folder (apart from the build copy itself) and no network beyond this machine."""
    if sys.platform == "darwin" and Path("/usr/bin/sandbox-exec").exists():
        return ["/usr/bin/sandbox-exec", "-p", PROFILE.format(build=build), "sh", "run.sh"], True
    return ["sh", "run.sh"], False


def names(result_list):
    return sorted(t.id().split(".")[-1] for t, _ in result_list)


class Server:
    """The build's server, running in `copy`. It can be killed and started again."""
    def __init__(self, copy, extra_env):
        self.copy, self.extra, self.proc, self.url, self.n_data = copy, extra_env, None, None, 0
        self.command, self.boxed = server_command(copy)
        self.data = copy / "bench-data-0"

    def start(self):
        port = free_port()
        env = dict(os.environ, PORT=str(port), DATA_DIR=str(self.data), **self.extra)
        self.proc = subprocess.Popen(self.command, cwd=self.copy, env=env, start_new_session=True,
                                     stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        self.url = f"http://127.0.0.1:{port}"
        for _ in range(100):
            try:
                urllib.request.urlopen(self.url + "/health", timeout=1)
                return True
            except Exception:  # noqa: BLE001
                if self.proc.poll() is not None:
                    return False
                time.sleep(0.2)
        return False

    def kill(self):
        if self.proc is None:
            return
        try:
            os.killpg(self.proc.pid, signal.SIGKILL)
        except ProcessLookupError:
            pass
        self.proc.wait()

    def restart(self, fresh=False):
        """Kill without warning, start again on the same saved data (or on none, if `fresh`)."""
        self.kill()
        if fresh:
            self.n_data += 1
            self.data = self.copy / f"bench-data-{self.n_data}"
        if not self.start():
            raise RuntimeError("server did not come back after a restart")
        self.publish()

    def publish(self):
        """Tell the test modules where the server is now."""
        os.environ["BENCH_URL"] = self.url
        for name in ("bench", "test_m1", "test_m2"):
            if name in sys.modules:
                sys.modules[name].URL = self.url


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("build")
    ap.add_argument("--milestone", default="m1", choices=MILESTONES)
    ap.add_argument("--env", action="append", default=[])
    args = ap.parse_args()
    build = Path(args.build).resolve()
    try:
        shown = str(build.relative_to(ROOT))
    except ValueError:
        shown = build.name
    out = {"build": shown, "milestone": args.milestone}
    if not (build / "run.sh").exists():
        print(json.dumps(dict(out, started=False, error="no run.sh")))
        return 1
    tmp = Path(tempfile.mkdtemp(prefix="bench-score-")).resolve()
    copy = tmp / "build"
    shutil.copytree(build, copy, ignore=shutil.ignore_patterns(".git", "__pycache__", "*.pyc"))
    server = Server(copy, dict(e.split("=", 1) for e in args.env))
    out["server_sandboxed"] = server.boxed
    try:
        if not server.start():
            print(json.dumps(dict(out, started=False, error="server did not answer /health in 20s")))
            return 1
        os.environ["BENCH_URL"] = server.url
        sys.path.insert(0, str(ROOT / "hidden" / "tests"))
        import bench
        bench.BUILD_DIR, bench._restart = copy, server.restart
        server.publish()
        loader = unittest.defaultTestLoader
        total, skipped, failed, key, details, suites = 0, 0, [], {}, {}, {}
        for m in MILESTONES[:MILESTONES.index(args.milestone) + 1]:
            suite = loader.loadTestsFromName(f"test_{m}")
            server.publish()
            result = unittest.TextTestRunner(stream=io.StringIO(), verbosity=0).run(suite)
            bad = sorted(set(names(result.failures) + names(result.errors)))
            answer_key = getattr(sys.modules[f"test_{m}"], "AnswerKey", None)
            for t in (loader.getTestCaseNames(answer_key) if answer_key else []):
                k = t.split("_")[1]
                key[k] = key.get(k, True) and t not in bad
            details.update({t.id().split(".")[-1]: tb.strip().splitlines()[-1][:300]
                            for t, tb in result.failures + result.errors})
            suites[m] = {"total": suite.countTestCases(), "failed": len(bad), "failed_tests": bad}
            total += suite.countTestCases()
            skipped += len(result.skipped)
            failed += bad
            if server.proc.poll() is not None:  # the server died during this suite: bring it back
                try:
                    server.restart()
                except RuntimeError:
                    pass
        print(json.dumps(dict(out, started=True, total=total, passed=total - len(failed),
                              skipped=skipped, suites=suites, failed=failed,
                              key_decisions={k: ("right" if v else "wrong")
                                             for k, v in sorted(key.items(), key=lambda kv: int(kv[0][1:]))},
                              details=details), indent=2))
        return 0
    finally:
        server.kill()
        shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    sys.exit(main())
