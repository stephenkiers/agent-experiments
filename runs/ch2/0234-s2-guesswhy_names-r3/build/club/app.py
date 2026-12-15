"""The service as a function: request in, (status, JSON body) out.

No HTTP in here, so it can be tested directly. One lock makes every request
(and the background tick) run one at a time, which keeps the waiting list in
strict first-come order.
"""
import re
import threading
import traceback

from .auth import Auth, LINK_REPLY
from .clock import format_utc
from .errors import ApiError
from .members import Members
from .trips import Trips

NOT_FOUND = "We could not find what you asked for."
SERVER_FAULT = "Something went wrong on our side. Please try again later."


def _int(text):
    return int(text) if text.isdigit() else None


class App:
    def __init__(self, ctx, error_log):
        self.ctx = ctx
        self.error_log = error_log
        self.lock = threading.RLock()
        self.auth = Auth(ctx)
        self.trips = Trips(ctx)
        self.members = Members(ctx, self.auth, self.trips)
        # (method, path pattern, handler, who may call: None=anyone, "member", "organiser")
        self.routes = [(m, re.compile("^" + p + "$"), h, who) for m, p, h, who in [
            ("GET", "/health", self._health, None),
            ("POST", "/login/request", self._login_request, None),
            ("POST", "/login", self._login, None),
            ("POST", "/logout", self._logout, "member"),
            ("GET", "/members", lambda r: (200, self.members.list()), "organiser"),
            ("POST", "/members", lambda r: self.members.add(r.me, r.body), "organiser"),
            ("PATCH", r"/members/(\d+)",
             lambda r, i: self.members.edit(r.me, int(i), r.body), "organiser"),
            ("DELETE", r"/members/(\d+)",
             lambda r, i: self.members.remove(r.me, int(i)), "organiser"),
            ("GET", "/trips", self._list_trips, "member"),
            ("POST", "/trips", lambda r: self.trips.create(r.me, r.body), "organiser"),
            ("GET", r"/trips/(\d+)",
             lambda r, i: (200, self.trips.get(r.me, int(i))), "member"),
            ("PATCH", r"/trips/(\d+)",
             lambda r, i: self.trips.edit(r.me, int(i), r.body), "organiser"),
            ("POST", r"/trips/(\d+)/cancel",
             lambda r, i: self.trips.cancel(r.me, int(i)), "organiser"),
            ("POST", r"/trips/(\d+)/signup",
             lambda r, i: self.trips.signup(r.me, int(i), r.body), "member"),
            ("POST", r"/trips/(\d+)/dropout",
             lambda r, i: self.trips.dropout(r.me, int(i), r.body), "member"),
            ("POST", r"/trips/(\d+)/accept",
             lambda r, i: self.trips.accept(r.me, int(i), r.body), "member"),
            ("GET", "/log", self._log, "organiser"),
            ("GET", "/mail/failures",
             lambda r: (200, {"failures": self.ctx.mailer.failures()}), "organiser"),
        ]]

    # ------------------------------------------------------------ dispatching
    def handle(self, method, path, query, auth_header, body):
        """Returns (status, dict). Never raises."""
        with self.lock:
            try:
                self._housekeeping()
                result = self._dispatch(method, path, query, auth_header, body)
                self._housekeeping()
                return result
            except ApiError as exc:
                self.ctx.store.reload()      # drop anything half done
                return exc.status, exc.body()
            except Exception:
                self.ctx.store.reload()
                self._record_error(f"{method} {path}")
                return 500, {"message": SERVER_FAULT}

    def _dispatch(self, method, path, query, auth_header, body):
        matched_path = False
        for route_method, pattern, handler, who in self.routes:
            match = pattern.match(path)
            if not match:
                continue
            matched_path = True
            if route_method != method:
                continue
            request = _Request(query, body, auth_header)
            if who:
                request.me = self.auth.authenticate(auth_header)
                if who == "organiser" and not request.me["organiser"]:
                    raise ApiError(403, "Only organisers can do this.")
            if not isinstance(body, dict):
                raise ApiError(400, "The request body must be a JSON object.")
            return handler(request, *match.groups())
        raise ApiError(405 if matched_path else 404,
                       "That action is not available." if matched_path else NOT_FOUND)

    def _housekeeping(self):
        """Work that is due by the clock: offers expiring, reminders, mail retries.
        Saved before mail is sent, so a crash can repeat a send but never lose one."""
        self.auth.prune()
        self.trips.housekeeping()
        store = self.ctx.store
        store.save_if_changed()
        self.ctx.mailer.deliver()
        store.save_if_changed()

    def tick(self):
        """Called a few times a second by the background thread."""
        with self.lock:
            try:
                self._housekeeping()
            except Exception:
                self.ctx.store.reload()
                self._record_error("background tick")

    def _record_error(self, what):
        with open(self.error_log, "a", encoding="utf-8") as handle:
            handle.write(f"{format_utc(self.ctx.now())} {what}\n{traceback.format_exc()}\n")

    # --------------------------------------------------------------- handlers
    def _health(self, request):
        return 200, {"status": "ok"}

    def _login_request(self, request):
        email = request.body.get("email")
        if not isinstance(email, str) or not email.strip():
            raise ApiError(400, "Please give your email address.", "email")
        self.auth.request_link(email)
        return 200, dict(LINK_REPLY)

    def _login(self, request):
        token = request.body.get("token")
        return 200, self.auth.login(token if isinstance(token, str) else "")

    def _logout(self, request):
        self.auth.logout(request.auth_header)
        return 200, {}

    def _list_trips(self, request):
        past = request.query.get("include_past", [""])[0].lower() in ("true", "1", "yes")
        return 200, self.trips.list(request.me, past)

    def _log(self, request):
        return 200, {"log": list(reversed(self.ctx.store.data["log"]))}


class _Request:
    def __init__(self, query, body, auth_header):
        self.query = query
        self.body = body
        self.auth_header = auth_header
        self.me = None
