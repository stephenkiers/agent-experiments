"""Taking everything out as one JSON file, and starting a new server from it.

Login links, sessions and login links still waiting to be sent are left out:
they are keys, not club records, and members simply log in again.
"""

import json

from . import clock, store
from .errors import StartupError

FORMAT = "walking-club-export"
RECORDS = ("next_member_id", "next_trip_id", "next_mail_id",
           "members", "trips", "log", "mail_queue", "mail_failures")


def export(app, state, now, actor):
    document = {"format": FORMAT, "version": 1, "exported_at": clock.stamp(now)}
    document.update({key: state[key] for key in RECORDS})
    document["mail_queue"] = [m for m in state["mail_queue"] if m["kind"] != "login"]
    return 200, json.loads(json.dumps(document))  # a copy, detached from live data


def read(path):
    """Load an export file into a fresh state, checking it hangs together."""
    try:
        with open(path, encoding="utf-8-sig") as handle:
            document = json.load(handle)
        if document["format"] != FORMAT or document["version"] != 1:
            raise ValueError("it is not an export from this service")
        state = store.empty_state()
        state.update({key: document[key] for key in RECORDS})
        _check(state)
    except KeyError as error:
        raise StartupError(f"Cannot import {path}: something is missing: {error}.")
    except (OSError, ValueError, TypeError, AttributeError) as error:
        raise StartupError(f"Cannot import {path}: {error}")
    return state


def _require(condition, problem):
    if not condition:
        raise ValueError(problem)


def _check(state):
    for key in ("log", "mail_queue", "mail_failures"):
        _require(isinstance(state[key], list), f"'{key}' is not a list")
    for key, member in state["members"].items():
        _require(key == str(member["id"]) and member["id"] < state["next_member_id"],
                 "a member id is wrong")
        for field in ("email", "name", "phone"):
            _require(isinstance(member[field], str), f"a member has a bad {field}")
        _require(member["name"].strip(), "a member has no name")
        _require(type(member["organiser"]) is bool and type(member["active"]) is bool,
                 "a member record is damaged")
    for message in state["mail_queue"]:
        _require(type(message["id"]) is int and message["id"] < state["next_mail_id"]
                 and all(isinstance(message[k], str) for k in ("to", "subject", "body", "kind")),
                 "a waiting email is damaged")
    known = {m["id"] for m in state["members"].values()}
    for key, trip in state["trips"].items():
        _require(key == str(trip["id"]) and trip["id"] < state["next_trip_id"],
                 "a trip id is wrong")
        clock.parse(trip["starts_at"])
        _require(isinstance(trip["title"], str) and type(trip["places"]) is int,
                 "a trip record is damaged")
        for field in ("cancelled", "was_full", "alert_checked"):
            _require(type(trip[field]) is bool, "a trip record is damaged")
        _require(set(trip["contacts"]) <= known, "a trip contact is not a member")
        booked = [b["member_id"] for b in trip["bookings"]]
        _require(set(booked) <= known, "a booking is for someone who is not a member")
        _require(len(booked) == len(set(booked)), "a member is booked twice on one trip")
        for booking in trip["bookings"]:
            _require(booking["status"] in ("going", "waiting"), "a booking has a bad status")
            _require(booking["guest_name"] is None or isinstance(booking["guest_name"], str),
                     "a booking has a bad guest name")
            for field in ("reminded", "lapsed", "told_open", "offered"):
                _require(type(booking[field]) is bool, "a booking is damaged")
            if booking["claim_until"] is not None:
                clock.parse(booking["claim_until"])
