"""The endpoints. Each feature adds its handlers and registers them here."""

from . import actionlog, booking, login_api, mail, member_api, transfer, trip_api
from .web import ORGANISER, PUBLIC


def health(request):
    return {"ok": True}


def mail_failures(request):
    with request.app.db.read() as conn:
        return {"failures": mail.failures(conn)}


def organiser_log(request):
    with request.app.db.read() as conn:
        return {"log": actionlog.entries(conn)}


def export(request):
    app = request.app
    with app.mailer.between_sends, app.db.read() as conn:
        return transfer.export(conn)


def register(router):
    router.add("GET", "/health", health, access=PUBLIC)
    router.add("GET", "/mail/failures", mail_failures, access=ORGANISER)
    router.add("GET", "/log", organiser_log, access=ORGANISER)
    router.add("GET", "/export", export, access=ORGANISER)

    router.add("POST", "/login/request", login_api.request_link, access=PUBLIC)
    router.add("POST", "/login", login_api.log_in, access=PUBLIC)
    router.add("POST", "/logout", login_api.log_out)
    router.add("POST", "/logout/all", login_api.log_out_everywhere)

    router.add("GET", "/members", member_api.list_members, access=ORGANISER)
    router.add("POST", "/members", member_api.add_member, access=ORGANISER)
    router.add("GET", "/members/me", member_api.show_me)
    router.add("PATCH", "/members/me", member_api.change_me)
    router.add("PATCH", "/members/{id}", member_api.change_member, access=ORGANISER)
    router.add("DELETE", "/members/{id}", member_api.switch_off, access=ORGANISER)
    router.add("POST", "/members/{id}/erase", member_api.erase, access=ORGANISER)

    router.add("GET", "/trips", trip_api.list_trips)
    router.add("POST", "/trips", trip_api.create, access=ORGANISER)
    router.add("GET", "/trips/{id}", trip_api.show)
    router.add("PATCH", "/trips/{id}", trip_api.change, access=ORGANISER)
    router.add("POST", "/trips/{id}/cancel", trip_api.cancel, access=ORGANISER)

    router.add("POST", "/trips/{id}/signup", booking.sign_up)
    router.add("POST", "/trips/{id}/dropout", booking.drop_out)
    router.add("POST", "/trips/{id}/accept", booking.accept)
    router.add("DELETE", "/trips/{id}/guest", booking.remove_guest)
