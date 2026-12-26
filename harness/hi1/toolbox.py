#!/usr/bin/env python3
"""HI1: the `toolbox` sandbox (queue/tests/160-HI1.md, "Sandbox pilot"). A folder of packages a build
starts from, and one local Postgres the build and its markers can reach.

usage: toolbox.py prepare [--force]   build the template folder (needs the network, once)
       toolbox.py info                what the template holds: versions, hash, size
       toolbox.py db-up               start the Postgres container
       toolbox.py db-new [NAME]       make a fresh empty database and print its connection string
       toolbox.py db-down             stop and remove the container, with every database in it

The template is $BENCH_WORK/HI1/toolbox-template (default ~/planning-bench-work/HI1/toolbox-template),
outside this repository. build.py --sandbox toolbox copies it into each new work folder: a real copy,
never a link, because an installer run through a linked node_modules empties the folder it points at.

No model is called and nothing here touches the ledger."""
import argparse, hashlib, json, re, secrets, shutil, subprocess, sys, time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import lib  # noqa: E402

TEMPLATE = lib.WORKROOT / "toolbox-template"
SETTINGS = lib.HERE / "sandbox-settings-toolbox.json"
# The whole list. Exact versions: a change here is a new template, and its hash changes.
PACKAGES = {"typescript": "7.1.2", "tsx": "4.23.16", "@types/node": "24.19.5", "pg": "8.23.1",
            "@types/pg": "8.23.1", "sharp": "0.35.6"}
HASHED = ("package.json", "package-lock.json", "TOOLBOX.md", ".gitignore")
ENV_VAR = "DATABASE_URL"
CONTAINER = "planning-bench-hi1-toolbox-pg"
IMAGE = "postgres:16"               # already on this machine; never pulled (--pull never)
HOST, PORT = "127.0.0.1", 55432     # the port is the one opened in sandbox-settings-toolbox.json
ADMIN_PASSWORD = "hi1-toolbox-throwaway"    # made up; the server is bound to 127.0.0.1 and holds made-up data

TOOLBOX_MD = """# What is in this folder already

The stack is TypeScript on Node {node}, with Postgres for storage.

## Installed

These packages are in `node_modules` here, and nothing else is (beyond what they need themselves):

{packages}

Run a TypeScript file with `node --import tsx file.ts`. Check types with `npx tsc --noEmit`.
`npx tsx file.ts` does not work here: it opens a local socket, which is not allowed.

Nothing else can be installed. There is no network: `npm install`, `npx` of a package that is not
listed above, and any download will fail. If you need something that is not here, write it yourself.

## The database

One Postgres {pg_major} database, empty, for this folder only. Its connection string is in the
environment variable `{env}`, for example:

```ts
import pg from "pg";
const pool = new pg.Pool({{ connectionString: process.env.{env} }});
```

There is no `psql` here; reach the database from Node with `pg`. You own this one database and can
create tables and schemas in it. You cannot create other databases. That database is the only thing
on the network you can reach.
"""


def run(*cmd, **kw):
    return subprocess.run(list(cmd), capture_output=True, text=True, **kw)


def settings_difference():
    """Every key path where the toolbox settings file differs from harness/sandbox-settings.json,
    as {path: [closed value, toolbox value]}; a key one file lacks shows as None."""
    def flat(value, at=""):
        if isinstance(value, dict):
            return {k2: v2 for k, v in value.items() for k2, v2 in flat(v, f"{at}.{k}" if at else k).items()}
        return {at: value}
    closed, ours = flat(json.loads(lib.c.SETTINGS.read_text())), flat(json.loads(SETTINGS.read_text()))
    return {k: [closed.get(k), ours.get(k)] for k in sorted(set(closed) | set(ours)) if closed.get(k) != ours.get(k)}


# What it takes to reach the database, found by trying it on CLI 2.1.358 (macOS): allowLocalPorts lets a
# sandboxed command connect to that one port on this machine, with no listening. It has no effect while
# strictAllowlist is true, so that key is left out; with an empty allowedDomains and no prompts
# (--permission-prompts none, denyInsteadOfPrompting) every other host is still refused.
DIFFERENCE = {"sandbox.network.allowLocalPorts": [None, [PORT]], "sandbox.network.strictAllowlist": [True, None]}


def sandbox_port():
    """Stop unless the toolbox settings file is the closed one plus the database's port and nothing more."""
    got = settings_difference()
    if got != DIFFERENCE:
        sys.exit(f"{SETTINGS.name} differs from {lib.c.SETTINGS.name} by {got}; it may differ only by {DIFFERENCE}")
    return PORT


# ---- the template

def installed(folder=None):
    """{package: version actually in node_modules} for the fixed list; None where one is missing."""
    folder = Path(folder or TEMPLATE)
    out = {}
    for name in PACKAGES:
        f = folder / "node_modules" / name / "package.json"
        out[name] = json.loads(f.read_text())["version"] if f.exists() else None
    return out


def template_hash(folder=None):
    """One hash over the files that fix the template: the lockfile carries every package's own hash."""
    folder = Path(folder or TEMPLATE)
    h = hashlib.sha256()
    for name in HASHED:
        h.update(name.encode() + b"\0" + (folder / name).read_bytes() + b"\0")
    return h.hexdigest()


def info(folder=None):
    """What build.json records about the template. Stops if the template is missing or not as pinned."""
    folder = Path(folder or TEMPLATE)
    if not all((folder / n).exists() for n in HASHED) or not (folder / "node_modules").is_dir():
        sys.exit(f"no toolbox template at {lib.tilde(str(folder))}; run: python3 harness/hi1/toolbox.py prepare")
    if (folder / "node_modules").is_symlink():
        sys.exit("the template's node_modules is a link; remove the link (rm, never rm -r) and run prepare")
    got = installed(folder)
    if got != PACKAGES:
        sys.exit(f"the template holds {got}, not the pinned {PACKAGES}; run prepare --force")
    return {"template_sha256": template_hash(folder), "packages": got, "env_var": ENV_VAR}


def size_of(folder):
    files = [p for p in Path(folder).rglob("*") if p.is_file() and not p.is_symlink()]
    return len(files), sum(p.stat().st_size for p in files)


def prepare(force=False):
    lib.outside(TEMPLATE)
    if TEMPLATE.exists():
        if not force:
            sys.exit(f"{lib.tilde(str(TEMPLATE))} exists; --force rebuilds it")
        shutil.rmtree(TEMPLATE)
    new = TEMPLATE.with_name(TEMPLATE.name + ".new")
    if new.exists():
        shutil.rmtree(new)
    new.mkdir(parents=True)
    (new / "package.json").write_text(json.dumps(
        {"name": "service", "version": "0.0.0", "private": True, "dependencies": PACKAGES}, indent=2) + "\n")
    (new / ".gitignore").write_text("node_modules/\n")      # the harness commits the work folder after each session
    r = run("npm", "install", "--save-exact", "--no-audit", "--no-fund", cwd=new)
    if r.returncode:
        sys.exit("npm install failed:\n" + r.stderr[-2000:])
    node = run("node", "--version").stdout.strip().lstrip("v").split(".")[0]
    (new / "TOOLBOX.md").write_text(TOOLBOX_MD.format(
        node=node, pg_major=IMAGE.split(":")[1], env=ENV_VAR,
        packages="\n".join(f"- `{n}` {v}" for n, v in PACKAGES.items())))
    new.rename(TEMPLATE)
    return report()


def report():
    files, size = size_of(TEMPLATE)
    return {**info(), "template": lib.tilde(str(TEMPLATE)), "files": files, "megabytes": round(size / 1e6, 1),
            "node": run("node", "--version").stdout.strip(), "npm": run("npm", "--version").stdout.strip()}


def copy_into(work):
    """Copy the template into a work folder that is about to be given to a session. A real copy. The
    links npm makes inside node_modules/.bin are kept as they are: they point inside the copy."""
    work, facts = Path(work), info()
    shutil.copytree(TEMPLATE, work, symlinks=True, dirs_exist_ok=True)
    if (work / "node_modules").is_symlink():
        sys.exit("node_modules in the work folder is a link; it must be a copy")
    root = work.resolve()
    for p in (work / "node_modules").rglob("*"):
        if p.is_symlink() and root not in p.resolve().parents:
            sys.exit(f"{p.relative_to(work)} links out of the work folder")
    if installed(work) != PACKAGES or template_hash(work) != facts["template_sha256"]:
        sys.exit("the copy does not match the template")
    return facts


# ---- the database

def db_running():
    r = run("docker", "ps", "--filter", f"name=^/{CONTAINER}$", "--format", "{{.Names}}")
    return r.stdout.strip() == CONTAINER


def psql(sql, db="postgres"):
    r = run("docker", "exec", CONTAINER, "psql", "-U", "postgres", "-d", db, "-v", "ON_ERROR_STOP=1", "-Atqc", sql)
    if r.returncode:
        sys.exit(f"psql failed: {r.stderr.strip()}")
    return r.stdout.strip()


def db_up(wait=60):
    if db_running():
        return {"container": CONTAINER, "already_running": True, "host": HOST, "port": PORT}
    # --pull never: only the image already here. Published on 127.0.0.1 only. No volume is named, so
    # db-down's `rm -v` takes the data with it.
    r = run("docker", "run", "-d", "--pull", "never", "--name", CONTAINER, "--label", "planning-bench=hi1-toolbox",
            "-e", f"POSTGRES_PASSWORD={ADMIN_PASSWORD}", "-p", f"{HOST}:{PORT}:5432", IMAGE)
    if r.returncode:
        sys.exit(f"could not start {CONTAINER}: {r.stderr.strip()}")
    end = time.time() + wait
    while time.time() < end:
        # over TCP: the first start runs a socket-only server before the real one
        if run("docker", "exec", CONTAINER, "pg_isready", "-h", "127.0.0.1", "-U", "postgres").returncode == 0:
            # sessions get their own role each; nobody else may connect to the maintenance databases
            psql("REVOKE CONNECT ON DATABASE postgres FROM PUBLIC; REVOKE CONNECT ON DATABASE template1 FROM PUBLIC")
            return {"container": CONTAINER, "already_running": False, "host": HOST, "port": PORT}
        time.sleep(1)
    sys.exit(f"{CONTAINER} started but Postgres did not answer in {wait}s")


def db_down():
    if not run("docker", "ps", "-a", "--filter", f"name=^/{CONTAINER}$", "--format", "{{.Names}}").stdout.strip():
        return {"container": CONTAINER, "removed": False}
    r = run("docker", "rm", "-f", "-v", CONTAINER)
    if r.returncode:
        sys.exit(f"could not remove {CONTAINER}: {r.stderr.strip()}")
    return {"container": CONTAINER, "removed": True}


def new_database(name=None):
    """A fresh empty database with its own login, which owns it and can connect to no other database
    (so one build or marker cannot read another's). The name says nothing about the arm.
    Returns {"name", "url"}."""
    name = name or f"db_{time.strftime('%m%d%H%M%S')}_{secrets.token_hex(3)}"
    if not re.fullmatch(r"[a-z][a-z0-9_]{0,50}", name):
        sys.exit("a database name is lower-case letters, digits and _, starting with a letter")
    if not db_running():
        sys.exit(f"{CONTAINER} is not running; run: python3 harness/hi1/toolbox.py db-up")
    if psql(f"SELECT 1 FROM pg_database WHERE datname = '{name}'") or psql(f"SELECT 1 FROM pg_roles WHERE rolname = '{name}'"):
        sys.exit(f"database or role {name} exists already; a fresh one needs a new name")
    password = secrets.token_hex(8)
    psql(f"CREATE ROLE {name} LOGIN PASSWORD '{password}'")
    psql(f"CREATE DATABASE {name} OWNER {name}")
    psql(f"REVOKE CONNECT ON DATABASE {name} FROM PUBLIC")
    return {"name": name, "url": f"postgresql://{name}:{password}@{HOST}:{PORT}/{name}"}


def start(work):
    """Everything a toolbox session's folder needs: the template copied in and a fresh database.
    Returns (what the record keeps, the environment for the session)."""
    sandbox_port()
    if not db_running():
        sys.exit(f"{CONTAINER} is not running; run: python3 harness/hi1/toolbox.py db-up")
    facts = copy_into(work)
    db = new_database()
    return ({**facts, "settings": SETTINGS.name, "settings_sha256": lib.sha(SETTINGS.read_text()),
             "database": db["name"], "database_host": f"{HOST}:{PORT}", "database_image": IMAGE},
            {ENV_VAR: db["url"]})


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("command", choices=("prepare", "info", "db-up", "db-new", "db-down"))
    ap.add_argument("name", nargs="?", help="db-new: the database's name (default: a new one)")
    ap.add_argument("--force", action="store_true", help="prepare: rebuild a template that exists")
    a = ap.parse_args(argv)
    if a.command == "prepare":
        print(json.dumps(prepare(a.force), indent=1))
    elif a.command == "info":
        print(json.dumps(report(), indent=1))
    elif a.command == "db-up":
        print(json.dumps(db_up()))
    elif a.command == "db-down":
        print(json.dumps(db_down()))
    else:
        print(new_database(a.name)["url"])


if __name__ == "__main__":
    main()
