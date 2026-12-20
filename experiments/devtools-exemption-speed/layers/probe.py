#!/usr/bin/env python3
"""Layer 1, the probe: how long does a newly written program take to start, with and without the
Developer Tools exemption?

    python3 probe.py prepare TEMPLATES          (once; compiles the templates, untimed)
    python3 probe.py arm TEMPLATES WORK OUT.json [--quick]

`arm` runs inside the shell being measured (an exempt or a non-exempt tmux server; see run.py).
Every program it times is new: each copy of a template gets a unique 16-character nonce patched
into its bytes and is re-signed ad hoc (`codesign --force --sign -`), so its code-directory hash
has never been seen and no cached verdict applies. Copies are made before timing starts. Nothing is
warmed up except the dlopen host, which is the same file in every round.

Kinds (N new programs each):
  script      `#!/bin/sh` scripts (what the earlier runs probed)               N = 10, 100
  macho       a tiny C program                                                  N = 10, 100, 1000
  rust_empty  `fn main() {}` built by rustc (Cargo PR #15908's case)            N = 10, serial
  cargo100    100 Rust integration-test binaries, run one after another,
              which is what `cargo test` does (Cargo PR #15908's 100 tests)    N = 100, serial
  dylib       a tiny C library loaded with dlopen by one already-run host       N = 10, 100
`script` and `macho` run both serially and in parallel (one at a time per worker, cpu_count
workers). After the first launch, the first 10 macho copies are run again to show the cached time.
"""
import argparse
import concurrent.futures as cf
import json
import os
import secrets
import shutil
import statistics
import subprocess
import sys
import time

NONCE = b"NONCE:"
MACHO_C = r'''static const char nonce[] = "NONCE:0000000000000000";
int main(void) { volatile const char *p = nonce; return p[0] == 'X'; }
'''
DYLIB_C = r'''const char *probe_nonce = "NONCE:0000000000000000";
int probe_fn(void) { return 7; }
'''
HOST_C = r'''#include <dlfcn.h>
#include <stdio.h>
#include <time.h>
int main(int argc, char **argv) {
  printf("[");
  for (int i = 1; i < argc; i++) {
    unsigned long long a = clock_gettime_nsec_np(CLOCK_UPTIME_RAW);
    void *h = dlopen(argv[i], RTLD_NOW | RTLD_LOCAL);
    unsigned long long b = clock_gettime_nsec_np(CLOCK_UPTIME_RAW);
    if (!h) { fprintf(stderr, "%s\n", dlerror()); return 1; }
    printf("%s%.3f", i > 1 ? "," : "", (b - a) / 1e6);
  }
  printf("]\n");
  return 0;
}
'''
RUST_EMPTY = 'fn main() { std::hint::black_box("NONCE:0000000000000000"); }\n'
RUST_TEST = '#[test]\nfn t() { std::hint::black_box("NONCE:0000000000000000"); }\n'


def run(cmd, **kw):
    return subprocess.run(cmd, check=True, capture_output=True, text=True, **kw)


def prepare(t):
    os.makedirs(t, exist_ok=True)
    for name, src in (("macho.c", MACHO_C), ("lib.c", DYLIB_C), ("host.c", HOST_C),
                      ("empty.rs", RUST_EMPTY)):
        with open(f"{t}/{name}", "w") as f:
            f.write(src)
    run(["clang", "-O1", "-o", f"{t}/macho", f"{t}/macho.c"])
    run(["clang", "-O1", "-dynamiclib", "-o", f"{t}/lib.dylib", f"{t}/lib.c"])
    run(["clang", "-O1", "-o", f"{t}/host", f"{t}/host.c"])
    run(["rustc", "-C", "opt-level=0", "-o", f"{t}/rust_empty", f"{t}/empty.rs"])
    crate = f"{t}/xp100"
    os.makedirs(f"{crate}/src", exist_ok=True)
    os.makedirs(f"{crate}/tests", exist_ok=True)
    with open(f"{crate}/Cargo.toml", "w") as f:
        f.write('[package]\nname = "xp100"\nversion = "0.1.0"\nedition = "2021"\n\n[workspace]\n')
    open(f"{crate}/src/lib.rs", "w").close()
    for i in range(100):
        with open(f"{crate}/tests/t{i:03d}.rs", "w") as f:
            f.write(RUST_TEST)
    run(["cargo", "test", "--no-run", "--offline", "-q"], cwd=crate)
    deps = f"{crate}/target/debug/deps"
    out = f"{t}/cargo100"
    os.makedirs(out, exist_ok=True)
    for name in os.listdir(deps):
        base, _, h = name.partition("-")
        if len(base) == 4 and base[0] == "t" and base[1:].isdigit() and "." not in h:
            shutil.copy2(f"{deps}/{name}", f"{out}/{base}")
    n = len(os.listdir(out))
    if n != 100:
        sys.exit(f"expected 100 test binaries, found {n}")
    for name in ("macho", "lib.dylib", "rust_empty", f"cargo100/t000"):
        if NONCE not in open(f"{t}/{name}", "rb").read():
            sys.exit(f"nonce not found in {name}")
    print("prepared")


def fresh_copy(src, dst):
    """Copy src to dst with a new nonce and an ad hoc signature: a program never run before."""
    data = bytearray(open(src, "rb").read())
    nonce = secrets.token_hex(8).encode()
    i = data.find(NONCE)
    if i < 0:
        raise SystemExit(f"no nonce in {src}")
    while i >= 0:
        data[i + 6:i + 22] = nonce
        i = data.find(NONCE, i + 1)
    with open(dst, "wb") as f:
        f.write(data)
    os.chmod(dst, 0o755)
    if not dst.endswith(".sh"):
        run(["codesign", "--force", "--sign", "-", dst])


def make(kind, t, d, n):
    os.makedirs(d, exist_ok=True)
    paths = []
    for i in range(n):
        if kind == "script":
            p = f"{d}/{i}.sh"
            with open(p, "w") as f:
                f.write(f"#!/bin/sh\n# {secrets.token_hex(8)}\n")
            os.chmod(p, 0o755)
        elif kind == "cargo100":
            p = f"{d}/t{i:03d}"
        else:
            p = f"{d}/{i}" + (".dylib" if kind == "dylib" else "")
        paths.append(p)
    if kind == "script":
        return paths
    src = {"macho": f"{t}/macho", "dylib": f"{t}/lib.dylib", "rust_empty": f"{t}/rust_empty"}
    with cf.ThreadPoolExecutor(8) as ex:
        jobs = [ex.submit(fresh_copy, f"{t}/cargo100/t{i:03d}" if kind == "cargo100" else src[kind], p)
                for i, p in enumerate(paths)]
        for j in jobs:
            j.result()
    return paths


def time_one(p, args=()):
    a = time.perf_counter()
    subprocess.run([p, *args], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    return (time.perf_counter() - a) * 1000


def stats(ms, wall_ms=None):
    ms = sorted(ms)
    row = {"n": len(ms), "median_ms": round(statistics.median(ms), 2),
           "p90_ms": round(ms[int(0.9 * (len(ms) - 1))], 2), "max_ms": round(ms[-1], 2),
           "sum_ms": round(sum(ms), 1)}
    if wall_ms is not None:
        row["wall_ms"] = round(wall_ms, 1)
    return row


def serial(paths, args=()):
    a = time.perf_counter()
    ms = [time_one(p, args) for p in paths]
    return stats(ms, (time.perf_counter() - a) * 1000)


def parallel(paths):
    a = time.perf_counter()
    with cf.ThreadPoolExecutor(os.cpu_count()) as ex:
        ms = list(ex.map(time_one, paths))
    return stats(ms, (time.perf_counter() - a) * 1000)


def scanner_cpu():
    out = subprocess.run(["ps", "-Ao", "time=,comm="], capture_output=True, text=True).stdout
    total = 0.0
    for line in out.splitlines():
        t, c = line.strip().split(None, 1)
        if c.rsplit("/", 1)[-1] in ("XprotectService", "syspolicyd", "trustd"):
            v = 0.0
            for part in t.replace("-", ":").split(":"):
                v = v * 60 + float(part)
            total += v
    return total


def arm(t, work, out, quick):
    shutil.rmtree(work, ignore_errors=True)
    os.makedirs(work)
    sizes = {"script": (10, 100), "macho": (10, 100, 1000), "dylib": (10, 100),
             "rust_empty": (10,), "cargo100": (100,)}
    if quick:
        sizes = {k: (10,) for k in sizes}
    res = {"started": time.strftime("%F %T"), "load0": round(os.getloadavg()[0], 2), "runs": []}
    # The same check the earlier runs used, so a wrong shell is caught.
    check = make("script", t, f"{work}/check", 15)
    res["check_script_median_ms"] = round(statistics.median(time_one(p) for p in check), 1)
    host = f"{work}/host"
    shutil.copy2(f"{t}/host", host)
    subprocess.run([host], capture_output=True)
    subprocess.run([host], capture_output=True)
    scan0 = scanner_cpu()
    for kind, ns in sizes.items():
        for n in ns:
            modes = ("serial", "parallel") if kind in ("script", "macho") else ("serial",)
            for mode in modes:
                d = f"{work}/{kind}-{n}-{mode}"
                paths = make(kind, t, d, n)
                s0 = scanner_cpu()
                if kind == "dylib":
                    a = time.perf_counter()
                    r = run([host, *paths])
                    row = stats(json.loads(r.stdout), (time.perf_counter() - a) * 1000)
                elif kind == "cargo100":
                    row = serial(paths, ("-q",))
                elif mode == "serial":
                    row = serial(paths)
                else:
                    row = parallel(paths)
                row.update(kind=kind, mode=mode, scanner_cpu_s=round(scanner_cpu() - s0, 2))
                res["runs"].append(row)
                print(json.dumps(row), flush=True)
                if kind == "macho" and mode == "serial" and n == ns[0]:
                    again = serial(paths)
                    again.update(kind="macho_second_launch", mode="serial")
                    res["runs"].append(again)
                shutil.rmtree(d)
    res["scanner_cpu_s"] = round(scanner_cpu() - scan0, 2)
    res["finished"] = time.strftime("%F %T")
    with open(out, "w") as f:
        json.dump(res, f, indent=1)
    shutil.rmtree(work, ignore_errors=True)


def main():
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("prepare")
    p.add_argument("templates")
    a = sub.add_parser("arm")
    a.add_argument("templates")
    a.add_argument("work")
    a.add_argument("out")
    a.add_argument("--quick", action="store_true")
    c = sub.add_parser("check", help="median ms of 15 new scripts, as JSON to OUT")
    c.add_argument("work")
    c.add_argument("out")
    x = ap.parse_args()
    if x.cmd == "check":
        paths = make("script", None, x.work, 15)
        ms = round(statistics.median(time_one(p) for p in paths), 1)
        shutil.rmtree(x.work, ignore_errors=True)
        with open(x.out, "w") as f:
            json.dump({"check_script_median_ms": ms}, f)
    elif x.cmd == "prepare":
        prepare(x.templates)
    else:
        arm(x.templates, x.work, x.out, x.quick)


if __name__ == "__main__":
    main()
