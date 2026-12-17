"""Tests for setting up, changing, cancelling, listing and reading trips.

Sign-ups come in a later ticket, so tests that need people on a trip put
bookings straight into the store with ``book()``.

Run from the repository root:  python3 -m unittest discover -s tests -t .
"""

import os

from tests.test_members import BOSS, LoginHelpers

SOON = "2027-05-10T08:00:00Z"
LATER = "2027-06-01T08:00:00Z"


class TripHelpers(LoginHelpers):
    def setUp(self):
        super().setUp()
        self.app = self.make_app()
        self.boss = self.log_in(self.app, BOSS)

    def create(self, title="Ridge walk", starts_at=SOON, places=10, headers=None):
        status, body = self.call(self.app, "POST", "/trips",
                                 {"title": title, "starts_at": starts_at, "places": places},
                                 headers=headers or self.boss)
        self.assertEqual(status, 201, body)
        return body["id"]

    def member(self, email, name="Mary Oliver", organiser=False):
        member_id = self.add(self.app, self.boss, email, name=name, organiser=organiser)
        return member_id, self.log_in(self.app, email)

    def book(self, trip_id, member_id, where="going", guest_name=None):
        with self.app.store.transaction() as state:
            state["trips"][str(trip_id)][where].append(
                {"member_id": member_id, "guest_name": guest_name, "since": "2027-05-01T08:00:00Z"})

    def get(self, path, headers=None):
        status, body = self.call(self.app, "GET", path, headers=headers or self.boss)
        self.assertEqual(status, 200, body)
        return body

    def trip_mails(self):
        """Everything in the outbox except login links."""
        if not os.path.isdir(os.path.join(self.data_dir, "outbox")):
            return []
        return [m for m in self.outbox() if m["kind"] != "login"]

    def log_actions(self, trip_id):
        return [(e["action"], e["by"]) for e in self.get(f"/log?trip_id={trip_id}")["log"]]


class CreateAndReadTests(TripHelpers):
    def test_create_and_read_back(self):
        trip_id = self.create()
        trip = self.get(f"/trips/{trip_id}")
        self.assertEqual(trip["id"], trip_id)
        self.assertEqual((trip["title"], trip["starts_at"], trip["places"]),
                         ("Ridge walk", SOON, 10))
        self.assertEqual(trip["places_taken"], 0)
        self.assertFalse(trip["cancelled"])
        self.assertEqual(trip["contacts"], [{"member_id": 1, "name": "boss"}])
        self.assertEqual(trip["me"], {"status": "none"})
        self.assertEqual((trip["going"], trip["waiting"], trip["waiting_count"]), ([], [], 0))
        self.assertEqual(self.log_actions(trip_id), [("trip_created", BOSS)])

    def test_input_is_checked(self):
        bad = [
            {"starts_at": SOON, "places": 5},
            {"title": "  ", "starts_at": SOON, "places": 5},
            {"title": "x", "starts_at": "next tuesday", "places": 5},
            {"title": "x", "starts_at": "2027-05-10T08:00:00", "places": 5},  # no zone
            {"title": "x", "starts_at": "2027-04-30T08:00:00Z", "places": 5},  # past
            {"title": "x", "starts_at": "2027-05-01T08:00:00Z", "places": 5},  # now
            {"title": "x", "starts_at": SOON, "places": 0},
            {"title": "x", "starts_at": SOON, "places": 2.5},
            {"title": "x", "starts_at": SOON, "places": "4"},
            {"title": "x", "starts_at": SOON, "places": True},
            {"title": "x", "starts_at": SOON, "places": 5, "colour": "red"},
        ]
        for body in bad:
            status, reply = self.call(self.app, "POST", "/trips", body, headers=self.boss)
            self.assertEqual((status, reply["error"]), (400, "invalid_input"), body)
        self.assertEqual(self.get("/trips")["trips"], [])

    def test_members_can_read_but_not_change(self):
        trip_id = self.create()
        _, mary = self.member("mary@example.com")
        self.assertEqual(len(self.get("/trips", mary)["trips"]), 1)
        trip = self.get(f"/trips/{trip_id}", mary)
        self.assertNotIn("waiting_count", trip)
        self.assertNotIn("going", trip)
        self.assertNotIn("waiting", trip)
        for method, path, body in (("POST", "/trips", {"title": "x", "starts_at": SOON, "places": 1}),
                                   ("PATCH", f"/trips/{trip_id}", {"title": "Mine"}),
                                   ("POST", f"/trips/{trip_id}/cancel", None)):
            status, reply = self.call(self.app, method, path, body, headers=mary)
            self.assertEqual((status, reply["error"]), (403, "not_allowed"))
        self.assertEqual(self.call(self.app, "GET", "/trips")[0], 401)

    def test_unknown_trip_is_404(self):
        for method, path in (("GET", "/trips/99"), ("PATCH", "/trips/99"),
                             ("POST", "/trips/99/cancel")):
            status, reply = self.call(self.app, method, path, {}, headers=self.boss)
            self.assertEqual((status, reply["error"]), (404, "not_found"))

    def test_views_of_who_is_going(self):
        trip_id = self.create()
        mary_id, mary = self.member("mary@example.com", "Mary Oliver")
        john_id, john = self.member("john@example.com", "John Smith")
        cher_id, cher = self.member("cher@example.com", "Cher")
        self.book(trip_id, mary_id)
        self.book(trip_id, john_id, guest_name="Ann Smith")
        self.book(trip_id, cher_id, where="waiting")

        organiser_view = self.get(f"/trips/{trip_id}")
        self.assertEqual(organiser_view["places_taken"], 3)
        self.assertEqual(organiser_view["waiting_count"], 1)
        self.assertEqual(organiser_view["going"][1], {"member_id": john_id, "name": "John Smith",
                                                      "phone": "0123", "guest_name": "Ann Smith"})
        self.assertEqual([p["member_id"] for p in organiser_view["waiting"]], [cher_id])

        going_view = self.get(f"/trips/{trip_id}", mary)
        self.assertEqual(going_view["going"], [{"name": "Mary O."}, {"name": "John S. + guest"}])
        self.assertEqual(going_view["me"], {"status": "going"})
        self.assertNotIn("waiting", going_view)

        waiting_view = self.get(f"/trips/{trip_id}", cher)
        self.assertEqual(waiting_view["me"], {"status": "waiting", "position": 1})
        self.assertNotIn("going", waiting_view)
        self.assertEqual(waiting_view["places_taken"], 3)


class ListTests(TripHelpers):
    def test_upcoming_soonest_first_and_past_on_request(self):
        later = self.create("Later", LATER)
        soon = self.create("Soon", SOON)
        old = self.create("Old", "2027-05-02T08:00:00Z")
        self.call(self.app, "POST", f"/trips/{later}/cancel", headers=self.boss)
        self.set_now("2027-05-03T08:00:00Z")
        listed = self.get("/trips")["trips"]
        self.assertEqual([t["id"] for t in listed], [soon, later])
        self.assertEqual([t["cancelled"] for t in listed], [False, True])
        self.assertEqual([t["id"] for t in self.get("/trips?past=true")["trips"]], [old, soon, later])
        self.assertEqual([t["id"] for t in self.get("/trips?past=false")["trips"]], [soon, later])
        status, reply = self.call(self.app, "GET", "/trips?past=maybe", headers=self.boss)
        self.assertEqual((status, reply["error"]), (400, "invalid_input"))

    def test_list_entries_have_the_trip_shape(self):
        self.create()
        entry = self.get("/trips")["trips"][0]
        for key in ("id", "title", "starts_at", "places", "places_taken", "cancelled",
                    "contacts", "me", "waiting_count"):
            self.assertIn(key, entry)


class ChangeTests(TripHelpers):
    def test_edit_title_places_and_time(self):
        trip_id = self.create()
        status, reply = self.call(self.app, "PATCH", f"/trips/{trip_id}",
                                  {"title": "Long ridge walk", "places": 12, "starts_at": LATER},
                                  headers=self.boss)
        self.assertEqual((status, reply), (200, {}))
        trip = self.get(f"/trips/{trip_id}")
        self.assertEqual((trip["title"], trip["places"], trip["starts_at"]),
                         ("Long ridge walk", 12, LATER))
        self.assertEqual(self.log_actions(trip_id), [("trip_created", BOSS), ("trip_changed", BOSS)])

    def test_edit_input_is_checked(self):
        trip_id = self.create()
        for body in ({"places": 0}, {"starts_at": "2027-04-01T08:00:00Z"}, {"title": ""},
                     {"contacts": "1"}, {"contacts": [1, "2"]}, {"contacts": [99]}, {"when": 1}):
            status, reply = self.call(self.app, "PATCH", f"/trips/{trip_id}", body, headers=self.boss)
            self.assertEqual((status, reply["error"]), (400, "invalid_input"), body)
        self.assertEqual(self.get(f"/trips/{trip_id}")["places"], 10)

    def test_no_change_is_not_logged(self):
        trip_id = self.create()
        self.call(self.app, "PATCH", f"/trips/{trip_id}",
                  {"title": "Ridge walk", "places": 10, "starts_at": SOON}, headers=self.boss)
        self.assertEqual(self.log_actions(trip_id), [("trip_created", BOSS)])

    def test_lowering_places_leaves_trip_over_full(self):
        trip_id = self.create(places=3)
        ids = [self.member(f"m{n}@example.com")[0] for n in range(3)]
        for member_id in ids:
            self.book(trip_id, member_id)
        self.call(self.app, "PATCH", f"/trips/{trip_id}", {"places": 1}, headers=self.boss)
        trip = self.get(f"/trips/{trip_id}")
        self.assertEqual((trip["places"], trip["places_taken"]), (1, 3))
        self.assertEqual([p["member_id"] for p in trip["going"]], ids)

    def test_time_change_mails_going_and_waiting_and_title_change_mails_nobody(self):
        trip_id = self.create(places=1)  # full, so Cher really is waiting
        mary_id, _ = self.member("mary@example.com")
        cher_id, _ = self.member("cher@example.com", "Cher")
        self.member("other@example.com")
        self.book(trip_id, mary_id)
        self.book(trip_id, cher_id, where="waiting")

        self.call(self.app, "PATCH", f"/trips/{trip_id}", {"title": "Renamed"}, headers=self.boss)
        self.assertEqual(self.trip_mails(), [])

        self.call(self.app, "PATCH", f"/trips/{trip_id}",
                  {"starts_at": "2027-05-10T13:30:00Z"}, headers=self.boss)
        mails = self.trip_mails()
        self.assertEqual(sorted(m["to"] for m in mails), ["cher@example.com", "mary@example.com"])
        for mail in mails:
            self.assertEqual(mail["kind"], "time_changed")
            self.assertEqual(mail["reply_to"], [BOSS])
            self.assertIn("14:30", mail["body"])  # club time: London summer time
            self.assertIn("Renamed", mail["subject"])
        cher_mail = next(m for m in mails if m["to"] == "cher@example.com")
        self.assertIn("position 1", cher_mail["body"])
        self.assertNotIn("Mary", cher_mail["body"])

    def test_started_trips_cannot_be_edited_or_cancelled(self):
        trip_id = self.create()
        self.set_now(SOON)
        for method, path, body in (("PATCH", f"/trips/{trip_id}", {"title": "x"}),
                                   ("POST", f"/trips/{trip_id}/cancel", None)):
            status, reply = self.call(self.app, method, path, body, headers=self.boss)
            self.assertEqual((status, reply["error"]), (409, "trip_started"))


class CancelTests(TripHelpers):
    def test_cancel_mails_everyone_and_stays_listed(self):
        trip_id = self.create()
        mary_id, mary = self.member("mary@example.com")
        cher_id, _ = self.member("cher@example.com", "Cher")
        self.book(trip_id, mary_id, guest_name="Ann")
        self.book(trip_id, cher_id, where="waiting")
        self.assertEqual(self.call(self.app, "POST", f"/trips/{trip_id}/cancel", headers=self.boss),
                         (200, {}))
        mails = self.trip_mails()
        self.assertEqual(sorted(m["to"] for m in mails), ["cher@example.com", "mary@example.com"])
        self.assertEqual({m["kind"] for m in mails}, {"cancelled"})
        self.assertTrue(self.get(f"/trips/{trip_id}", mary)["cancelled"])
        self.assertEqual(self.log_actions(trip_id)[-1], ("trip_cancelled", BOSS))

    def test_cancelled_trip_cannot_be_changed_or_cancelled_again(self):
        trip_id = self.create()
        self.call(self.app, "POST", f"/trips/{trip_id}/cancel", headers=self.boss)
        for method, path, body in (("PATCH", f"/trips/{trip_id}", {"places": 3}),
                                   ("POST", f"/trips/{trip_id}/cancel", None)):
            status, reply = self.call(self.app, method, path, body, headers=self.boss)
            self.assertEqual((status, reply["error"]), (409, "trip_cancelled"))

    def test_hooks_run(self):
        seen = []
        for kind in ("time_changed", "places_changed", "cancelled"):
            getattr(self.app.trip_hooks, kind).append(
                lambda state, trip, now, kind=kind: seen.append(kind))
        trip_id = self.create()
        self.call(self.app, "PATCH", f"/trips/{trip_id}", {"title": "x"}, headers=self.boss)
        self.call(self.app, "PATCH", f"/trips/{trip_id}", {"places": 4, "starts_at": LATER},
                  headers=self.boss)
        self.call(self.app, "POST", f"/trips/{trip_id}/cancel", headers=self.boss)
        self.assertEqual(seen, ["time_changed", "places_changed", "cancelled"])


class ContactTests(TripHelpers):
    def test_creator_is_contact_and_contacts_can_be_changed_to_organisers(self):
        sue_id, sue = self.member("sue@example.com", "Sue Lead", organiser=True)
        mary_id, _ = self.member("mary@example.com")
        trip_id = self.create(headers=sue)
        self.assertEqual(self.get(f"/trips/{trip_id}")["contacts"],
                         [{"member_id": sue_id, "name": "Sue Lead"}])
        status, reply = self.call(self.app, "PATCH", f"/trips/{trip_id}",
                                  {"contacts": [sue_id, mary_id]}, headers=self.boss)
        self.assertEqual((status, reply["error"]), (400, "invalid_input"))
        self.call(self.app, "PATCH", f"/trips/{trip_id}", {"contacts": [1, sue_id]}, headers=self.boss)
        self.assertEqual([c["member_id"] for c in self.get(f"/trips/{trip_id}")["contacts"]],
                         [1, sue_id])
        self.assertEqual(self.log_actions(trip_id)[-1], ("trip_changed", BOSS))

    def test_reply_to_lists_contacts(self):
        sue_id, _ = self.member("sue@example.com", "Sue Lead", organiser=True)
        mary_id, _ = self.member("mary@example.com")
        trip_id = self.create()
        self.book(trip_id, mary_id)
        self.call(self.app, "PATCH", f"/trips/{trip_id}", {"contacts": [sue_id, 1]}, headers=self.boss)
        self.call(self.app, "POST", f"/trips/{trip_id}/cancel", headers=self.boss)
        self.assertEqual(self.trip_mails()[0]["reply_to"], ["sue@example.com", BOSS])

    def test_switched_off_or_demoted_organisers_are_removed(self):
        sue_id, _ = self.member("sue@example.com", "Sue Lead", organiser=True)
        tom_id, _ = self.member("tom@example.com", "Tom Lead", organiser=True)
        trip_id = self.create()
        self.call(self.app, "PATCH", f"/trips/{trip_id}", {"contacts": [sue_id, tom_id]},
                  headers=self.boss)
        self.call(self.app, "DELETE", f"/members/{sue_id}", headers=self.boss)
        self.call(self.app, "PATCH", f"/members/{tom_id}", {"organiser": False}, headers=self.boss)
        self.assertEqual(self.get(f"/trips/{trip_id}")["contacts"], [])

    def test_with_no_contacts_reply_to_falls_back(self):
        mary_id, _ = self.member("mary@example.com")
        trip_id = self.create()
        self.book(trip_id, mary_id)
        self.call(self.app, "PATCH", f"/trips/{trip_id}", {"contacts": []}, headers=self.boss)
        self.call(self.app, "POST", f"/trips/{trip_id}/cancel", headers=self.boss)
        self.assertEqual(self.trip_mails()[0]["reply_to"], [BOSS])

    def test_with_no_contacts_reply_to_uses_club_contact(self):
        self.app = self.make_app(config={"club_contact": "sec@club.org"})  # restart with the setting
        mary_id, _ = self.member("mary@example.com")
        trip_id = self.create()
        self.book(trip_id, mary_id)
        self.call(self.app, "PATCH", f"/trips/{trip_id}", {"contacts": []}, headers=self.boss)
        self.call(self.app, "POST", f"/trips/{trip_id}/cancel", headers=self.boss)
        self.assertEqual(self.trip_mails()[0]["reply_to"], ["sec@club.org"])

    def test_first_organiser_fallback_skips_a_switched_off_one(self):
        sue_id, sue = self.member("sue@example.com", "Sue Lead", organiser=True)
        mary_id, _ = self.member("mary@example.com")
        trip_id = self.create()
        self.book(trip_id, mary_id)
        self.call(self.app, "DELETE", "/members/1", headers=sue)  # the boss, sole contact
        self.call(self.app, "POST", f"/trips/{trip_id}/cancel", headers=sue)
        self.assertEqual(self.trip_mails()[0]["reply_to"], ["sue@example.com"])
