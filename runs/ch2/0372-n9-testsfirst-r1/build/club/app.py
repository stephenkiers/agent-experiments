"""The service: its routes, the units of work, and the timed work."""
import re
import threading
import urllib.parse

from . import auth, bookings, clock, errors, members, reminders, stats, trips, waitlist
from .config import Settings
from .context import Context
from .db import Database
from .errors import Refused
from .mail import Mailer

TICK_SECONDS = 0.5


class Request:
    def __init__(self, me, session, body, query, ids):
        self.me, self.session, self.body, self.query, self.ids = me, session, body, query, ids

    @property
    def id(self):
        return self.ids[0]


def _for_member(ctx, request):
    """Whose booking: your own, or `member_id` if an organiser says so."""
    member_id = request.body.get("member_id", request.me["id"])
    if member_id != request.me["id"] and not request.me["organiser"]:
        raise Refused(403, "Only an organiser can do this for someone else.")
    if type(member_id) is not int or not 0 < member_id < 2**62:
        raise Refused(400, "The value of member_id must be a member's number.")
    return members.find(ctx, member_id)


def _booking(action):
    def handler(ctx, r):
        member = _for_member(ctx, r)
        if not member["active"]:
            raise Refused(409, "This person is no longer a member.")
        if action is bookings.sign_up:
            return action(ctx, r.id, r.me, member, r.body)
        return action(ctx, r.id, r.me, member)
    return handler


def _log_out(ctx, r):
    auth.log_out(ctx, r.session)
    return {}


def _log_out_all(ctx, r):
    auth.log_out_everywhere(ctx, r.me["id"])
    return {}


# method, path, who may call it, success status, handler
ROUTES = [(method, re.compile(path.replace("{id}", r"(\d{1,12})")), who, status, handler)
          for method, path, who, status, handler in (
    ("GET", "/health", "anyone", 200, lambda c, r: {}),
    ("POST", "/login/request", "anyone", 200, lambda c, r: auth.request_link(c, r.body)),
    ("POST", "/login", "anyone", 200, lambda c, r: auth.log_in(c, r.body)),
    ("POST", "/logout", "member", 200, _log_out),
    ("POST", "/logout/all", "member", 200, _log_out_all),
    ("GET", "/members", "organiser", 200, lambda c, r: members.everyone(c)),
    ("POST", "/members", "organiser", 201, lambda c, r: members.add(c, r.me, r.body)),
    ("PATCH", "/members/{id}", "organiser", 200,
     lambda c, r: members.update(c, r.id, r.me, r.body)),
    ("DELETE", "/members/{id}", "organiser", 200, lambda c, r: members.remove(c, r.id, r.me)),
    ("POST", "/members/{id}/erase", "organiser", 200,
     lambda c, r: members.erase(c, r.id, r.me)),
    ("GET", "/me/trips", "member", 200, lambda c, r: trips.booked(c, r.me)),
    ("GET", "/trips", "member", 200,
     lambda c, r: trips.listing(c, r.me, r.query.get("past") == ["true"])),
    ("POST", "/trips", "organiser", 201, lambda c, r: trips.create(c, r.me, r.body)),
    ("GET", "/trips/{id}", "member", 200, lambda c, r: trips.show(c, r.id, r.me)),
    ("PATCH", "/trips/{id}", "organiser", 200,
     lambda c, r: trips.update(c, r.id, r.me, r.body)),
    ("POST", "/trips/{id}/copy", "organiser", 201,
     lambda c, r: trips.copy(c, r.id, r.me, r.body)),
    ("POST", "/trips/{id}/cancel", "organiser", 200,
     lambda c, r: trips.cancel(c, r.id, r.me, r.body)),
    ("POST", "/trips/{id}/reopen", "organiser", 200,
     lambda c, r: trips.reopen(c, r.id, r.me)),
    ("POST", "/trips/{id}/signup", "member", 200, _booking(bookings.sign_up)),
    ("POST", "/trips/{id}/dropout", "member", 200, _booking(bookings.drop_out)),
    ("POST", "/trips/{id}/accept", "member", 200, _booking(bookings.accept)),
    ("DELETE", "/trips/{id}/guest", "member", 200, _booking(bookings.remove_guest)),
    ("GET", "/export", "organiser", 200, lambda c, r: trips.export(c)),
    ("GET", "/stats", "organiser", 200, lambda c, r: stats.summary(c)),
    ("GET", "/log", "organiser", 200, lambda c, r: members.history(c)),
    ("GET", "/mail/failures", "organiser", 200,
     lambda c, r: {"failures": c.mailer.failures(c.conn)}),
)]


class App:
    def __init__(self, data_dir, organiser_email=None, mail_sender=None):
        self.data_dir = data_dir
        self.settings = Settings(data_dir)   # first, so a mistake opens nothing
        self.db = Database(data_dir)
        self.mailer = Mailer(self.db, data_dir, mail_sender)
        self._stopped = threading.Event()
        self._timer = None
        self._add_first_organiser(organiser_email)

    def _add_first_organiser(self, address):
        """Once only, so that restarting never undoes a later change."""
        with self.db.transaction() as conn:
            if conn.execute("PRAGMA user_version").fetchone()[0]:
                return
            if not address or "@" not in address:
                raise ValueError("Set ORGANISER_EMAIL to the first organiser's email address.")
            ctx = self._context(conn)
            address = "".join(address.split())
            old = members.by_email(ctx, address)
            if old is None:
                members.insert(ctx, address, "Organiser", "", True)
            else:
                ctx.run("UPDATE members SET organiser = 1, active = 1 WHERE id = ?", old["id"])
            conn.execute("PRAGMA user_version = 1")

    def _context(self, conn):
        return Context(conn, self.settings.current(), clock.now(self.data_dir),
                       self.mailer, self.data_dir)

    def _timed_work(self):
        """Everything that happens because time has passed."""
        with self.db.transaction() as conn:
            ctx = self._context(conn)
            for trip in ctx.all("SELECT id FROM trips WHERE cancelled = 0 AND starts_at > ?",
                                clock.stamp(ctx.now)):
                waitlist.settle(ctx, trip["id"])
            reminders.send_due(ctx)
            auth.tidy(ctx)

    def tick(self):
        self._timed_work()
        self.mailer.nudge()

    def handle(self, method, target, session, body):
        """(status, reply) for one request. Raises Refused."""
        url = urllib.parse.urlsplit(target)
        path = url.path.rstrip("/") or "/"
        for route_method, pattern, who, status, handler in ROUTES:
            match = pattern.fullmatch(path)
            if match and route_method == method:
                break
        else:
            raise Refused(404, "There is nothing at that address.")
        if path == "/health":
            return status, {}
        try:
            with self.db.lock:
                self._timed_work()   # so the request sees things as they are now
                with self.db.transaction() as conn:
                    ctx = self._context(conn)
                    me = None
                    if who != "anyone":
                        me = auth.signed_in(ctx, session)
                        if who == "organiser" and not me["organiser"]:
                            raise Refused(403, "Only an organiser can do that.")
                    request = Request(me, session, body, urllib.parse.parse_qs(url.query),
                                      [int(g) for g in match.groups()])
                    reply = handler(ctx, request)
                self._timed_work()   # e.g. a reminder now due for a new place
        finally:
            self.mailer.nudge()
        return status, reply

    def start(self):
        """Run the timed work in the background."""
        def run():
            while not self._stopped.wait(TICK_SECONDS):
                try:
                    self.tick()
                except Exception as e:
                    errors.record(self.data_dir, "timed work failed", e)
        self.mailer.start()
        self._timer = threading.Thread(target=run, daemon=True)
        self._timer.start()

    def stop(self):
        self._stopped.set()
        self.mailer.stop()
        if self._timer:
            self._timer.join(2)
        self.db.close()
