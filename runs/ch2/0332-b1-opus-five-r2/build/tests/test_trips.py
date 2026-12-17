"""Tests for ticket 3: trips without bookings (create, change, cancel, list, read)."""

from club import events
from tests.helpers import ORGANISER, call
from tests.test_members import Base

FUTURE = "2027-05-01T08:00:00Z"


class TripBase(Base):
    def setUp(self):
        super().setUp()
        self.app = self.make_app()
        self.boss = self.log_in(self.app, ORGANISER)

    def member(self, email, name="Mary Oak", organiser=False):
        status, body = self.add(self.app, self.boss, email, name=name, organiser=organiser)
        self.assertEqual(status, 201, body)
        return body["id"], self.log_in(self.app, email)

    def create(self, who=None, **fields):
        body = {"title": "Kinder Scout", "starts_at": FUTURE, "places": 10}
        body.update(fields)
        return call(self.app, "POST", "/trips", body, headers=who or self.boss)

    def new_trip(self, **fields):
        status, body = self.create(**fields)
        self.assertEqual(status, 201, body)
        return body["id"]

    def get(self, trip_id, who=None):
        return call(self.app, "GET", f"/trips/{trip_id}", headers=who or self.boss)

    def patch(self, trip_id, body, who=None):
        return call(self.app, "PATCH", f"/trips/{trip_id}", body, headers=who or self.boss)

    def book(self, trip_id, member_id, status="going", guest_name=None):
        """Put a booking straight into the data (bookings arrive in a later ticket)."""
        with self.app.store.transaction() as state:
            state["trips"][str(trip_id)][status].append({"member_id": member_id, "guest_name": guest_name})

    def trip_mail(self):
        return [m for m in self.outbox() if m["kind"] != "login"]

    def log_actions(self):
        return [(e["action"], e["by"], e["trip_id"]) for e in call(self.app, "GET", "/log", headers=self.boss)[1]["log"]]


class CreateTests(TripBase):
    def test_create_and_read(self):
        trip_id = self.new_trip()
        self.assertIsInstance(trip_id, int)
        status, trip = self.get(trip_id)
        self.assertEqual(status, 200)
        self.assertEqual(trip["title"], "Kinder Scout")
        self.assertEqual(trip["starts_at"], FUTURE)
        self.assertEqual((trip["places"], trip["places_taken"], trip["cancelled"]), (10, 0, False))
        self.assertEqual(trip["contacts"], [{"member_id": 1, "name": "Boss"}])
        self.assertEqual(trip["me"], {"status": "none"})
        self.assertEqual((trip["going"], trip["waiting"], trip["waiting_count"]), ([], [], 0))
        self.assertIn(("trip_created", ORGANISER, trip_id), self.log_actions())

    def test_times_are_stored_in_utc(self):
        trip_id = self.new_trip(starts_at="2027-05-01T09:00:00+01:00")
        self.assertEqual(self.get(trip_id)[1]["starts_at"], FUTURE)

    def test_bad_input_is_refused(self):
        bad = [
            {"title": ""}, {"title": None}, {"title": 5},
            {"starts_at": "next Tuesday"}, {"starts_at": "2027-05-01T08:00:00"},
            {"starts_at": "2027-03-01T10:00:00Z"}, {"starts_at": "2026-01-01T00:00:00Z"},
            {"places": 0}, {"places": 1.5}, {"places": "3"}, {"places": True}, {"places": None},
        ]
        for fields in bad:
            status, body = self.create(**fields)
            self.assertEqual((status, body["error"]), (400, "invalid_input"), fields)
        self.assertEqual(call(self.app, "GET", "/trips", headers=self.boss)[1]["trips"], [])

    def test_members_cannot_create(self):
        _, mary = self.member("mary@example.org")
        status, body = self.create(who=mary)
        self.assertEqual((status, body["error"]), (403, "not_allowed"))
        self.assertEqual(call(self.app, "POST", "/trips", {})[0], 401)


class ChangeTests(TripBase):
    def test_change_title_places_and_time(self):
        trip_id = self.new_trip()
        self.assertEqual(self.patch(trip_id, {"title": "Mam Tor", "places": 4}), (200, {}))
        self.assertEqual(self.patch(trip_id, {"starts_at": "2027-05-02T08:00:00Z"}), (200, {}))
        trip = self.get(trip_id)[1]
        self.assertEqual((trip["title"], trip["places"], trip["starts_at"]), ("Mam Tor", 4, "2027-05-02T08:00:00Z"))
        self.assertEqual([a for a in self.log_actions() if a[0] == "trip_changed"],
                         [("trip_changed", ORGANISER, trip_id)] * 2)

    def test_bad_changes_are_refused(self):
        trip_id = self.new_trip()
        for fields in ({}, {"places": 0}, {"starts_at": "2027-02-01T00:00:00Z"}, {"title": " "},
                       {"contacts": "1"}, {"contacts": [99]}, {"contacts": [True]}):
            status, body = self.patch(trip_id, fields)
            self.assertEqual((status, body["error"]), (400, "invalid_input"), fields)
        self.assertEqual(self.patch(999, {"title": "x"})[1]["error"], "not_found")
        self.assertEqual(self.get(trip_id)[1]["title"], "Kinder Scout")

    def test_lowering_places_leaves_trip_over_full(self):
        trip_id = self.new_trip(places=3)
        ids = [self.member(f"m{i}@example.org", name=f"Walker {i}")[0] for i in range(3)]
        for member_id in ids:
            self.book(trip_id, member_id)
        self.assertEqual(self.patch(trip_id, {"places": 1}), (200, {}))
        trip = self.get(trip_id)[1]
        self.assertEqual((trip["places"], trip["places_taken"], len(trip["going"])), (1, 3, 3))
        self.assertEqual(self.trip_mail(), [])

    def test_time_change_mails_going_and_waiting_title_change_mails_nobody(self):
        trip_id = self.new_trip(places=1)  # full, so John really is waiting
        mary, _ = self.member("mary@example.org")
        john, _ = self.member("john@example.org", name="John Smith")
        self.book(trip_id, mary)
        self.book(trip_id, john, status="waiting")
        self.patch(trip_id, {"title": "Mam Tor"})
        self.assertEqual(self.trip_mail(), [])
        self.patch(trip_id, {"starts_at": "2027-05-02T08:00:00Z"})
        mail = self.trip_mail()
        self.assertEqual(sorted(m["to"] for m in mail), ["john@example.org", "mary@example.org"])
        for m in mail:
            self.assertEqual(m["kind"], "time_changed")
            self.assertEqual(m["reply_to"], [ORGANISER])
            self.assertIn("Mam Tor", m["subject"])
            self.assertIn("Sunday 2 May 2027 at 09:00", m["body"])  # club time, BST
        # Sending the same time again is not a change.
        self.patch(trip_id, {"starts_at": "2027-05-02T09:00:00+01:00"})
        self.assertEqual(len(self.trip_mail()), 2)

    def test_events_fire_for_time_and_places(self):
        seen = []
        self.app.events.on(events.TRIP_TIME_CHANGED, lambda s, t, now: seen.append("time"))
        self.app.events.on(events.TRIP_PLACES_CHANGED, lambda s, t, now: seen.append("places"))
        trip_id = self.new_trip()
        self.patch(trip_id, {"title": "Other"})
        self.patch(trip_id, {"places": 10})
        self.patch(trip_id, {"places": 12, "starts_at": "2027-06-01T08:00:00Z"})
        self.assertEqual(seen, ["time", "places"])

    def test_members_cannot_change_or_cancel(self):
        trip_id = self.new_trip()
        _, mary = self.member("mary@example.org")
        self.assertEqual(self.patch(trip_id, {"title": "Mine"}, who=mary)[1]["error"], "not_allowed")
        status, body = call(self.app, "POST", f"/trips/{trip_id}/cancel", headers=mary)
        self.assertEqual((status, body["error"]), (403, "not_allowed"))
        self.assertFalse(self.get(trip_id)[1]["cancelled"])

    def test_started_trip_cannot_be_changed_or_cancelled(self):
        trip_id = self.new_trip()
        self.set_now(FUTURE)
        status, body = self.patch(trip_id, {"title": "Late"})
        self.assertEqual((status, body["error"]), (409, "trip_started"))
        status, body = call(self.app, "POST", f"/trips/{trip_id}/cancel", headers=self.boss)
        self.assertEqual((status, body["error"]), (409, "trip_started"))


class CancelTests(TripBase):
    def test_cancel_mails_everyone_and_trip_stays_listed(self):
        trip_id = self.new_trip()
        mary, mary_session = self.member("mary@example.org")
        john, _ = self.member("john@example.org", name="John Smith")
        self.book(trip_id, mary)
        self.book(trip_id, john, status="waiting")
        self.assertEqual(call(self.app, "POST", f"/trips/{trip_id}/cancel", headers=self.boss), (200, {}))
        mail = self.trip_mail()
        self.assertEqual(sorted(m["to"] for m in mail), ["john@example.org", "mary@example.org"])
        self.assertEqual({m["kind"] for m in mail}, {"cancelled"})
        self.assertEqual(mail[0]["reply_to"], [ORGANISER])
        [listed] = call(self.app, "GET", "/trips", headers=mary_session)[1]["trips"]
        self.assertTrue(listed["cancelled"])
        self.assertIn(("trip_cancelled", ORGANISER, trip_id), self.log_actions())

    def test_cancelled_trip_cannot_be_changed_or_cancelled_again(self):
        trip_id = self.new_trip()
        call(self.app, "POST", f"/trips/{trip_id}/cancel", headers=self.boss)
        status, body = call(self.app, "POST", f"/trips/{trip_id}/cancel", headers=self.boss)
        self.assertEqual((status, body["error"]), (409, "trip_cancelled"))
        status, body = self.patch(trip_id, {"places": 20})
        self.assertEqual((status, body["error"]), (409, "trip_cancelled"))
        self.assertEqual(call(self.app, "POST", "/trips/999/cancel", headers=self.boss)[0], 404)


class ListTests(TripBase):
    def test_upcoming_soonest_first_and_past_on_request(self):
        late = self.new_trip(title="Late", starts_at="2027-06-01T08:00:00Z")
        soon = self.new_trip(title="Soon", starts_at="2027-03-02T08:00:00Z")
        middle = self.new_trip(title="Middle", starts_at=FUTURE)
        self.set_now("2027-04-01T00:00:00Z")
        trips = call(self.app, "GET", "/trips", headers=self.boss)[1]["trips"]
        self.assertEqual([t["id"] for t in trips], [middle, late])
        trips = call(self.app, "GET", "/trips?past=true", headers=self.boss)[1]["trips"]
        self.assertEqual([t["id"] for t in trips], [soon, middle, late])
        self.assertEqual(call(self.app, "GET", "/trips?past=maybe", headers=self.boss)[0], 400)
        self.assertEqual(call(self.app, "GET", "/trips")[0], 401)

    def test_member_view_hides_waiting_list_and_shows_short_names(self):
        trip_id = self.new_trip(places=2)
        mary, mary_session = self.member("mary@example.org", name="Mary Oak")
        john, john_session = self.member("john@example.org", name="John Smith")
        ann, ann_session = self.member("ann@example.org", name="Ann")
        self.book(trip_id, mary, guest_name="Pat Oak")
        self.book(trip_id, john, status="waiting")

        trip = self.get(trip_id, who=mary_session)[1]
        self.assertEqual(trip["going"], [{"name": "Mary O. + guest"}])
        self.assertEqual(trip["me"], {"status": "going"})
        self.assertEqual(trip["places_taken"], 2)
        self.assertNotIn("waiting", trip)
        self.assertNotIn("waiting_count", trip)

        trip = self.get(trip_id, who=john_session)[1]
        self.assertEqual(trip["me"], {"status": "waiting", "position": 1})
        self.assertNotIn("going", trip)
        self.assertNotIn("waiting_count", trip)
        self.assertEqual(self.get(trip_id, who=ann_session)[1]["me"], {"status": "none"})

        [listed] = call(self.app, "GET", "/trips", headers=john_session)[1]["trips"]
        self.assertNotIn("going", listed)
        self.assertNotIn("waiting_count", listed)

        trip = self.get(trip_id)[1]
        self.assertEqual(trip["going"], [{"member_id": mary, "name": "Mary Oak", "phone": "", "guest_name": "Pat Oak"}])
        self.assertEqual(trip["waiting"], [{"member_id": john, "name": "John Smith", "phone": "", "guest_name": None}])
        self.assertEqual(trip["waiting_count"], 1)
        self.assertEqual(self.get(999)[0], 404)


class ContactTests(TripBase):
    def test_contacts_are_organisers_and_reply_to_falls_back(self):
        trip_id = self.new_trip()
        kate, kate_session = self.member("kate@example.org", name="Kate Hill", organiser=True)
        mary, mary_session = self.member("mary@example.org")
        status, body = self.patch(trip_id, {"contacts": [mary]})
        self.assertEqual((status, body["error"]), (400, "invalid_input"))
        self.assertEqual(self.patch(trip_id, {"contacts": [kate, 1, kate]}, who=kate_session), (200, {}))
        self.assertEqual(self.get(trip_id, who=mary_session)[1]["contacts"],
                         [{"member_id": kate, "name": "Kate Hill"}, {"member_id": 1, "name": "Boss"}])

        self.book(trip_id, mary)
        self.patch(trip_id, {"starts_at": "2027-05-02T08:00:00Z"})
        self.assertEqual(self.trip_mail()[-1]["reply_to"], ["kate@example.org", ORGANISER])

        # A switched-off organiser leaves the contacts; with none left replies
        # go to the club contact (here the first organiser).
        call(self.app, "DELETE", f"/members/{kate}", headers=self.boss)
        self.assertEqual([c["member_id"] for c in self.get(trip_id)[1]["contacts"]], [1])
        self.patch(trip_id, {"contacts": []})
        self.assertEqual(self.get(trip_id)[1]["contacts"], [])
        self.patch(trip_id, {"starts_at": "2027-05-03T08:00:00Z"})
        self.assertEqual(self.trip_mail()[-1]["reply_to"], [ORGANISER])

    def test_demoted_organiser_leaves_contacts(self):
        kate, kate_session = self.member("kate@example.org", name="Kate Hill", organiser=True)
        status, body = self.create(who=kate_session)
        trip_id = body["id"]
        self.assertEqual([c["member_id"] for c in self.get(trip_id)[1]["contacts"]], [kate])
        call(self.app, "PATCH", f"/members/{kate}", {"organiser": False}, headers=self.boss)
        self.assertEqual(self.get(trip_id)[1]["contacts"], [])

    def test_club_contact_setting_is_the_fallback(self):
        self.write_config({"club_contact": "Secretary@Example.org"})
        self.app = self.make_app()
        trip_id = self.new_trip()
        mary, _ = self.member("mary@example.org")
        self.book(trip_id, mary)
        self.patch(trip_id, {"contacts": []})
        call(self.app, "POST", f"/trips/{trip_id}/cancel", headers=self.boss)
        self.assertEqual(self.trip_mail()[-1]["reply_to"], ["secretary@example.org"])
