"""HTTP: routes, JSON in and out, and starting the service."""
import json
import os
import re
import signal
import sys
import threading
import time
import traceback
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from . import claims, members, settings, timed
from .app import App
from .errors import Refused

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MAX_BODY = 64 * 1024
TICK = 0.25
ID = r"([0-9]{1,15})"

# Each route: method, path, who may call it, handler(app, db, actor, body, header, *ids).
# "open" needs no session, "user" any session, "treasurer" a treasurer's.
ROUTES = []


def route(method, path, who="user"):
    def register(handler):
        ROUTES.append((method, re.compile(path), who, handler))
        return handler
    return register


@route("GET", "/health", "open")
def health(app, db, actor, body, header):
    return 200, {"ok": True}


@route("POST", "/login/request", "open")
def login_request(app, db, actor, body, header):
    members.request_link(db, app.clock.now(), app.base_url, body)
    return 200, {"message": "Check your email for a login link."}


@route("POST", "/login", "open")
def login(app, db, actor, body, header):
    return 200, members.log_in(db, app.clock.now(), body)


@route("POST", "/logout")
def logout(app, db, actor, body, header):
    members.log_out(db, header)
    return 200, {}


@route("GET", "/members")
def list_members(app, db, actor, body, header):
    if not (actor["treasurer"] or actor["examiner"]):
        raise Refused(403, "only treasurers and the examiner can see the member list")
    return 200, {"members": members.listing(db)}


@route("POST", "/members", "treasurer")
def add_member(app, db, actor, body, header):
    return 201, {"id": members.add(db, actor, body)}


@route("DELETE", f"/members/{ID}", "treasurer")
def remove_member(app, db, actor, body, header, member_id):
    members.remove(db, actor, member_id)
    return 200, {}


@route("POST", "/claims")
def submit_claim(app, db, actor, body, header):
    return 201, {"id": claims.submit(db, app, actor, body)}


@route("GET", "/claims")
def list_claims(app, db, actor, body, header):
    return 200, {"claims": claims.listing(db, actor)}


@route("GET", f"/claims/{ID}")
def get_claim(app, db, actor, body, header, claim_id):
    return 200, claims.get(db, actor, claim_id)


@route("POST", f"/claims/{ID}/(approve|reject|paid|withdraw|resubmit)")
def act_on_claim(app, db, actor, body, header, claim_id, action):
    claims.ACTIONS[action](db, app, actor, claim_id, body)
    return 200, claims.get(db, actor, claim_id)


@route("GET", "/export/claims.csv")
def export(app, db, actor, body, header):
    return 200, claims.export_csv(db, actor)


@route("GET", "/settings")
def get_settings(app, db, actor, body, header):
    return 200, settings.view(db)


@route("PUT", "/settings", "treasurer")
def put_settings(app, db, actor, body, header):
    settings.update(db, actor, body)
    return 200, settings.view(db)


@route("GET", "/categories")
def get_categories(app, db, actor, body, header):
    return 200, {"categories": app.categories}


def parse_body(raw):
    if not raw.strip():
        return {}
    try:
        body = json.loads(raw.decode("utf-8"))
        # Rejects unpaired surrogates, which could not be stored.
        json.dumps(body, ensure_ascii=False).encode("utf-8")
    except (ValueError, RecursionError):
        raise Refused(400, "the request body is not valid JSON")
    if not isinstance(body, dict):
        raise Refused(400, "the request body must be a JSON object")
    return body


def dispatch(app, method, path, header, raw):
    """Returns (status, reply). A str reply is CSV; anything else is JSON."""
    path_known = False
    for route_method, pattern, who, handler in ROUTES:
        match = pattern.fullmatch(path)
        if not match:
            continue
        path_known = True
        if route_method != method:
            continue
        args = [int(g) if g.isdigit() else g for g in match.groups()]
        with app.transaction() as db:
            actor = None
            if who != "open":
                actor = members.authenticate(db, app.clock.now(), header)
            if who == "treasurer" and not actor["treasurer"]:
                raise Refused(403, "only a treasurer can do that")
            body = parse_body(raw)
            result = handler(app, db, actor, body, header, *args)
        app.mailer.after_change()
        return result
    if path_known:
        raise Refused(405, "that method is not allowed here")
    raise Refused(404, "no such address")


def make_handler(app):
    class Handler(BaseHTTPRequestHandler):
        timeout = 30

        def _serve(self):
            try:
                length = self.headers.get("Content-Length", "0")
                if not re.fullmatch(r"[0-9]{1,10}", length):
                    raise Refused(400, "bad Content-Length")
                if int(length) > MAX_BODY:
                    raise Refused(413, "the request is too large")
                raw = self.rfile.read(int(length))
                status, reply = dispatch(app, self.command, self.path.split("?")[0],
                                         self.headers.get("Authorization"), raw)
            except Refused as refusal:
                status, reply = refusal.status, refusal.body
            except Exception:
                traceback.print_exc()
                status, reply = 500, {"error": "something went wrong"}
            if isinstance(reply, str):
                content, kind = reply.encode("utf-8"), "text/csv; charset=utf-8"
            else:
                content, kind = json.dumps(reply).encode("utf-8"), "application/json"
            self.send_response(status)
            self.send_header("Content-Type", kind)
            self.send_header("Content-Length", str(len(content)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(content)

        do_GET = do_POST = do_PUT = do_DELETE = do_PATCH = _serve

    return Handler


class Server(ThreadingHTTPServer):
    request_queue_size = 64
    daemon_threads = True


def every_tick(job):
    """Run `job` for ever on a background thread; one failure does not stop it."""
    def loop():
        while True:
            try:
                job()
            except Exception:
                traceback.print_exc()
            time.sleep(TICK)
    threading.Thread(target=loop, daemon=True).start()


def main():
    try:
        port = int(os.environ["PORT"])
        data_dir = os.environ["DATA_DIR"]
    except (KeyError, ValueError):
        sys.exit("Set PORT (a number) and DATA_DIR. See README.md.")
    app = App(data_dir,
              settings.load_categories(os.path.join(ROOT, "categories.txt")),
              mail_command=os.environ.get("MAIL_COMMAND"),
              base_url=os.environ.get("BASE_URL") or "https://garden.example")
    try:
        with app.transaction() as db:
            members.create_first_treasurer(db, os.environ.get("TREASURER_EMAIL"))
    except Refused:
        sys.exit("Set TREASURER_EMAIL to the first treasurer's email address.")
    server = Server(("127.0.0.1", port), make_handler(app))
    # Timing and delivery are separate so that slow mail cannot delay the clock.
    every_tick(lambda: timed.run_due(app))
    every_tick(app.mailer.deliver)
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(0))
    print(f"Garden claims listening on http://127.0.0.1:{port}", flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
