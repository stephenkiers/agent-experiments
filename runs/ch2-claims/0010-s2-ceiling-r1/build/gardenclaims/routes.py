"""The API: which call does what, and who may make it."""
import re
from dataclasses import dataclass

from . import auth, claims, members, reports, settings
from .errors import forbidden

PUBLIC = None
ANYONE = "anyone logged in"
CLAIMANT = "claimant"    # any member except the examiner, who changes nothing
TREASURER = "treasurer"
READER = "reader"        # treasurer or examiner

_ALLOWED = {
    ANYONE: lambda member: True,
    CLAIMANT: lambda member: not member["examiner"],
    TREASURER: lambda member: member["treasurer"],
    READER: claims.sees_all,
}


@dataclass
class Request:
    app: object
    now: object
    body: dict
    query: dict
    session: str = None
    member: dict = None
    path_id: str = None


ROUTES = []


def route(method, pattern, access):
    def register(handler):
        regex = re.compile(pattern.replace("{id}", "([^/]+)"))
        ROUTES.append((method, regex, access, handler))
        return handler
    return register


def authorise(access, member):
    if not _ALLOWED[access](member):
        raise forbidden()


@route("GET", "/health", PUBLIC)
def health(request):
    return 200, {"status": "ok"}


@route("POST", "/login/request", PUBLIC)
def login_request(request):
    with request.app.store.transaction() as state:
        auth.request_link(state, request.now, request.body.get("email"))
    return 200, {}


@route("POST", "/login", PUBLIC)
def login(request):
    with request.app.store.transaction() as state:
        return 200, auth.log_in(state, request.now, request.body.get("token"))


@route("POST", "/logout", ANYONE)
def logout(request):
    with request.app.store.transaction() as state:
        auth.log_out(state, request.session)
    return 200, {}


@route("POST", "/members", TREASURER)
def add_member(request):
    with request.app.store.transaction() as state:
        return 201, {"id": members.add(state, request.body)["id"]}


@route("DELETE", "/members/{id}", TREASURER)
def remove_member(request):
    with request.app.store.transaction() as state:
        members.remove(state, request.path_id)
    return 200, {}


@route("POST", "/claims", CLAIMANT)
def submit_claim(request):
    with request.app.store.transaction() as state:
        claim_id = claims.submit(state, request.now, request.member, request.body,
                                 request.app.categories)
    return 201, {"id": claim_id}


@route("GET", "/claims", ANYONE)
def list_claims(request):
    state = request.app.store.state
    found = claims.visible(state, request.member, request.query.get("status"))
    return 200, {"claims": [claims.view(state, c) for c in found]}


@route("GET", "/claims/{id}", ANYONE)
def get_claim(request):
    state = request.app.store.state
    return 200, claims.view(state, claims.find(state, request.member, request.path_id))


def claim_action(name, access, action):
    """Register POST /claims/{id}/<name>."""
    def handler(request):
        with request.app.store.transaction() as state:
            action(state, request)
        return 200, {}
    route("POST", "/claims/{id}/" + name, access)(handler)


claim_action("approve", TREASURER, lambda state, r: claims.approve(
    state, r.now, r.member, r.path_id))
claim_action("reject", TREASURER, lambda state, r: claims.reject(
    state, r.now, r.member, r.path_id, r.body))
claim_action("paid", TREASURER, lambda state, r: claims.mark_paid(
    state, r.now, r.member, r.path_id, r.body))
claim_action("withdraw", CLAIMANT, lambda state, r: claims.withdraw(
    state, r.now, r.member, r.path_id))
claim_action("resubmit", CLAIMANT, lambda state, r: claims.resubmit(
    state, r.now, r.member, r.path_id, r.body, r.app.categories))


@route("GET", "/categories", ANYONE)
def get_categories(request):
    return 200, {"categories": request.app.categories}


@route("GET", "/settings", ANYONE)
def get_settings(request):
    return 200, settings.view(request.app.store.state)


@route("PUT", "/settings", TREASURER)
def put_settings(request):
    with request.app.store.transaction() as state:
        settings.update(state, request.body)
    return 200, settings.view(request.app.store.state)


@route("GET", "/summary", READER)
def get_summary(request):
    return 200, reports.summary(request.app.store.state, request.now)


@route("GET", "/export/claims.csv", READER)
def export_claims(request):
    return 200, reports.claims_csv(request.app.store.state)
