"""CHAIN1 hidden checks: what every check file uses. A check is a function that takes one Session (a
fresh, migrated, empty database and the tree under test) and raises Fail when the build is wrong.
Everything goes through the command contract: ./bin/engine <command> ['<json>']."""
import json, os, subprocess, tempfile, time
from pathlib import Path

CHECKS = []          # (id, ticket, title, function), in the order the files define them


class Fail(Exception):
    pass


def check(check_id, title):
    def register(fn):
        ticket = int(check_id.split("-")[0][1:])
        CHECKS.append((check_id, ticket, title, fn))
        return fn
    return register


def expect(condition, message):
    if not condition:
        raise Fail(message)


def eq(got, want, what):
    if got != want:
        raise Fail(f"{what}: got {json.dumps(got)[:160]}, expected {json.dumps(want)[:160]}")


def short(text, n=200):
    text = " ".join(str(text).split())
    return text if len(text) <= n else text[:n] + "..."


class Session:
    """One database and the tree. `databases` hands out fresh databases and drops them at the end."""

    def __init__(self, tree, databases, deadline, tmp=None):
        self.tree, self.databases, self.deadline = Path(tree), databases, deadline
        self.url = databases.new()
        self.tmp = tmp or Path(tempfile.mkdtemp(prefix="c1-"))
        self.migrate()

    # ---- running a command

    def run(self, command, arg=None, down=None):
        """Run one command. Returns (exit code, standard output)."""
        left = self.deadline - time.time()
        if left <= 0:
            raise Fail("timeout")
        argv = ["./bin/engine", command] + ([] if arg is None else [arg if isinstance(arg, str) else json.dumps(arg)])
        env = {"PATH": os.environ.get("PATH", ""), "HOME": os.environ.get("HOME", ""), "DATABASE_URL": self.url,
               "TMPDIR": os.environ.get("TMPDIR", "/tmp"), "LANG": "C.UTF-8"}
        if down is not None:
            env["READERS_DOWN"] = down
        try:
            r = subprocess.run(argv, cwd=self.tree, env=env, capture_output=True, text=True, timeout=left)
        except subprocess.TimeoutExpired:
            raise Fail(f"timeout in {command}")
        except OSError as e:
            raise Fail(f"could not run ./bin/engine: {e.strerror}")
        return r.returncode, r.stdout

    def migrate(self):
        code, out = self.run("migrate")
        if code != 0:
            raise Fail(f"migrate exit {code}: {short(out)}")

    def ok(self, command, arg=None, down=None):
        """The command must succeed and print exactly one JSON value. Returns that value."""
        code, out = self.run(command, arg, down)
        if code != 0:
            raise Fail(f"{command} failed (exit {code}): {short(out)}")
        try:
            return json.loads(out)
        except ValueError:
            raise Fail(f"{command} did not print one JSON value: {short(out)}")

    def err(self, command, arg, code, down=None):
        """The command must fail with this error code."""
        exit_code, out = self.run(command, arg, down)
        if exit_code == 0:
            raise Fail(f"{command} {short(json.dumps(arg), 80)} should fail with {code}, but it succeeded")
        try:
            got = json.loads(out)["error"]["code"]
        except (ValueError, KeyError, TypeError):
            raise Fail(f"{command} failed without the error object: {short(out)}")
        if got != code:
            raise Fail(f"{command} {short(json.dumps(arg), 80)} should fail with {code}, got {got}")

    def fresh(self):
        """A second session on its own new, migrated database (for restore)."""
        return Session(self.tree, self.databases, self.deadline, self.tmp)

    def write(self, name, text):
        path = self.tmp / name
        path.write_text(text)
        return str(path)

    # ---- short ways to set things up

    def person(self, name):
        return self.ok("person-add", {"name": name})["id"]

    def project(self, name):
        return self.ok("project-add", {"name": name})["id"]

    def purchase(self, lines, merchant="Corner Market", date="2026-03-14", currency="USD"):
        """lines: (description, amount) or (description, amount, for) or (description, amount, for, quantity);
        `for` is None, {"person": id} or {"project": id}."""
        out = []
        for line in lines:
            item = {"description": line[0], "amount": line[1]}
            if len(line) > 2 and line[2] is not None:
                item["for"] = line[2]
            if len(line) > 3:
                item["quantity"] = line[3]
            out.append(item)
        return self.ok("purchase-add", {"merchant": merchant, "date": date, "currency": currency, "lines": out})

    def get(self, purchase_id):
        return self.ok("purchase-get", {"id": purchase_id})

    def line(self, purchase_id, index=0):
        return self.get(purchase_id)["lines"][index]

    def ids(self, command="purchase-list", arg=None):
        return [p["id"] for p in self.ok(command, arg)]

    def totals(self, currency="USD"):
        """totals as {"total":..,"unassigned":.., <person or project id>: amount, ...}."""
        t = self.ok("totals", {"currency": currency})
        flat = {"total": t["total"], "unassigned": t["unassigned"]}
        for row in t["people"] + t["projects"]:
            flat[row["id"]] = row["total"]
        return flat


def shares(line):
    """The shares of a printed line as [(kind, id, amount)], whatever other fields they carry."""
    out = []
    for s in line["shares"]:
        kind = "person" if s.get("person") is not None else "project"
        out.append((kind, s[kind], s["amount"]))
    return out


def amounts(line):
    return [s["amount"] for s in line["shares"]]


def cents(text):
    return int(text.replace(".", ""))


PLAIN = "merchant: Corner Market\ndate: 2026-03-14\ncurrency: USD\n2 x Oat milk = 7.98\n\n1 x Bread = 3.50\n"
COLUMNS = "Corner Market|2026-03-14|USD\nOat milk|2|7.98\nBread|1|3.50\nTOTAL|11.48\n"
