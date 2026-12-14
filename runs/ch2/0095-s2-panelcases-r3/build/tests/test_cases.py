"""The worked examples in CASES.md, as the client confirmed or corrected them."""
import unittest

from .support import CHAIR, WALK, ClubTest


class HeldPlace(ClubTest):
    def setUp(self):
        super().setUp()
        self.add("Ann", "Priya", "Tom", "Dan")
        self.trip = self.walk(3)
        self.signup("Ann", self.trip)
        self.signup("Dan", self.trip)
        self.mail()

    def test_lone_place_is_held_for_the_waiting_pair(self):  # examples 1 and 2
        self.assertEqual(self.signup("Priya", self.trip, guest_name="Sam")["status"], "waiting")
        self.assertIn(("priya", "place_offered"), self.kinds(self.mail()))
        self.assertEqual(self.signup("Tom", self.trip), {"status": "waiting", "position": 2})
        self.signup("Dan", self.trip, 409, guest_name="Jo")
        self.accept("Tom", self.trip, 409)
        self.assertEqual(self.accept("Priya", self.trip), {"status": "going"})
        self.assertIsNone(self.view(self.trip, "Priya")["guest_name"])

    def test_unclaimed_place_passes_on(self):
        self.signup("Priya", self.trip, guest_name="Sam")
        self.signup("Tom", self.trip)
        self.mail()
        self.set_time("2027-05-02T08:00:01Z")
        self.assertEqual(self.names(self.trip), ["Ann", "Dan", "Tom"])
        self.assertEqual(self.names(self.trip, "waiting"), ["Priya"])
        self.assertEqual(self.kinds(self.mail()), [("tom", "promoted")])

    def test_after_a_lapse_anyone_may_take_it(self):
        self.signup("Priya", self.trip, guest_name="Sam")
        self.set_time("2027-05-02T08:00:01Z")
        self.accept("Priya", self.trip, 409)
        self.assertEqual(self.signup("Tom", self.trip)["status"], "going")

    def test_removing_the_guest_takes_the_place(self):  # example 9
        self.signup("Priya", self.trip, guest_name="Sam")
        self.mail()
        self.assertEqual(self.signup("Priya", self.trip, guest_name=None)["status"], "going")
        sent = self.mail()
        self.assertEqual(self.kinds(sent), [("priya", "guest_removed_promoted")])
        self.assertIn("Sam is no longer booked", sent[0]["body"])

    def test_single_passes_a_pair(self):  # example 27
        self.signup("Ann", self.trip, guest_name="Al")
        self.signup("Priya", self.trip, guest_name="Sam")
        self.signup("Tom", self.trip)
        self.assertEqual(self.view(self.trip, "Tom")["position"], 2)
        self.mail()
        self.signup("Ann", self.trip, guest_name="")
        self.assertIn(("tom", "promoted"), self.kinds(self.mail()))
        self.assertEqual(self.names(self.trip, "waiting"), ["Priya"])


class LateWindow(ClubTest):
    def setUp(self):
        super().setUp()
        self.add("Dan", "Ana", "Ben", "Cat", "Eve")

    def test_everyone_waiting_is_told_and_first_to_accept_gets_it(self):  # examples 3 and 4
        trip = self.walk(2)
        self.signup("Dan", trip)
        self.signup("Eve", trip)
        self.signup("Ana", trip, guest_name="Sam")
        self.signup("Ben", trip)
        self.signup("Cat", trip)
        self.before(6)
        self.mail()
        self.dropout("Dan", trip)
        sent = self.mail()
        self.assertEqual([m["to"].split("@")[0] for m in sent if m["kind"] == "place_free"], ["ana", "ben", "cat"])
        self.assertIn(("chair", "late_dropout"), self.kinds(sent))
        self.assertIn("only one place", self.accept("Ana", trip, 409)["error"])
        self.before(5)
        self.dropout("Eve", trip)
        sent = [m for m in self.mail() if m["kind"] == "place_free"]
        self.assertEqual(len(sent), 3)
        self.assertIn("2 free places", sent[0]["body"])
        self.accept("Ben", trip)
        self.accept("Cat", trip)
        self.assertIn("already been taken", self.accept("Ana", trip, 409)["error"])

    def test_newcomer_joins_the_queue_and_is_offered(self):
        trip = self.walk(1)
        self.signup("Dan", trip)
        self.signup("Ana", trip)
        self.before(6)
        self.dropout("Dan", trip)
        self.mail()
        self.assertEqual(self.signup("Ben", trip), {"status": "waiting", "position": 2})
        self.assertIn(("ben", "place_free"), self.kinds(self.mail()))

    def test_moving_a_walk_changes_which_rule_applies(self):  # examples 5 and 6
        trip = self.walk(1)
        self.signup("Dan", trip)
        self.signup("Ana", trip)
        self.before(10)
        self.dropout("Dan", trip)
        self.mail()
        self.call("PATCH", f"/trips/{trip}", self.chair, {"starts_at": "2027-05-22T09:00:00Z"})
        self.assertEqual(self.kinds(self.mail()), [("ana", "promoted"), ("ana", "time_changed")])
        self.signup("Ben", trip)
        self.call("PATCH", f"/trips/{trip}", self.chair, {"starts_at": "2027-05-15T17:00:00Z"})
        self.mail()
        self.dropout("Ana", trip)
        self.assertIn(("ben", "place_free"), self.kinds(self.mail()))
        self.assertEqual(self.names(trip), [])

    def test_guest_removed_late(self):  # example 10
        trip = self.walk(2)
        self.signup("Dan", trip, guest_name="Jo")
        self.signup("Ana", trip)
        self.before(5)
        self.mail()
        self.dropout("Dan", trip, guest_only=True)
        sent = self.mail()
        self.assertEqual(self.kinds(sent), [("ana", "place_free"), ("chair", "late_dropout"),
                                            ("dan", "guest_removed")])
        self.assertIn("07-Dan", self.mail_to("chair", [dict(m, to=m["to"].replace("club.org", "example.com"))
                                                       for m in sent])[0]["body"])

    def test_waiting_dropout_is_not_news(self):  # example 11
        trip = self.walk(1)
        self.signup("Dan", trip)
        self.signup("Ana", trip)
        self.signup("Ben", trip)
        self.before(3)
        self.mail()
        self.dropout("Ben", trip)
        self.assertEqual(self.kinds(self.mail()), [("ben", "dropped_out")])

    def test_switching_off_late(self):  # example 12
        trip = self.walk(2)
        self.signup("Dan", trip, guest_name="Jo")
        self.signup("Ana", trip)
        self.before(6)
        self.mail()
        self.call("DELETE", f"/members/{self.ids['Dan']}", self.chair)
        sent = self.mail()
        self.assertEqual(self.kinds(sent), [("ana", "place_free"), ("chair", "late_dropout")])
        notice = next(m for m in sent if m["kind"] == "late_dropout")
        self.assertIn("Dan Smith and their guest Jo have been taken off", notice["body"])
        self.call("GET", "/trips", self.sessions["Dan"], status=401)

    def test_nothing_after_the_start(self):  # example 13
        trip = self.walk(1)
        self.signup("Dan", trip)
        self.signup("Ana", trip)
        self.before(2)
        self.dropout("Dan", trip)
        self.mail()
        self.set_time("2027-05-15T09:05:00Z")
        self.assertEqual(self.accept("Ana", trip, 409)["error"], "This walk has already started.")
        self.assertEqual(self.mail(), [])


class Reminders(ClubTest):
    def setUp(self):
        super().setUp()
        self.add("Ben", "Eve", "Mary")

    def test_timing_and_wording(self):  # example 31
        trip = self.walk(5)
        self.signup("Ben", trip, guest_name="Jo Smith")
        self.signup("Mary", trip)
        self.mail()
        self.set_time("2027-05-13T07:59:59Z")
        self.assertEqual(self.mail(), [])
        self.set_time("2027-05-13T08:00:00Z")  # 09:00 in London
        sent = self.mail_to("Ben")
        self.assertEqual([m["kind"] for m in sent], ["reminder"])
        self.assertIn("Jo Smith is coming with you", sent[0]["body"])
        self.assertIn("Saturday 15 May 10:00", sent[0]["body"])
        self.assertNotIn("Mary", sent[0]["body"])
        self.assertEqual(sent[0]["reply_to"], [CHAIR])
        self.tick()
        self.assertEqual(self.mail(), [])

    def test_late_signup_and_rejoin(self):  # examples 14 and 15
        trip = self.walk(5)
        self.signup("Ben", trip)
        self.set_time("2027-05-14T15:00:00Z")
        self.mail()
        self.signup("Eve", trip)
        self.assertEqual(self.kinds(self.mail()), [("eve", "reminder"), ("eve", "signed_up")])
        self.dropout("Ben", trip)
        self.signup("Ben", trip)
        # Within 24 hours of the start, so the walk's contact hears of it too.
        self.assertEqual(self.kinds(self.mail()),
                         [("ben", "dropped_out"), ("ben", "signed_up"), ("chair", "late_dropout")])

    def test_moved_after_the_reminder(self):  # example 7
        trip = self.walk(5)
        self.signup("Ben", trip)
        self.set_time("2027-05-14T14:00:00Z")
        self.mail()
        self.call("PATCH", f"/trips/{trip}", self.chair, {"starts_at": "2027-05-16T09:00:00Z"})
        self.assertEqual(self.kinds(self.mail()), [("ben", "reminder"), ("ben", "time_changed")])

    def test_clock_change(self):  # example 32
        self.set_time("2027-03-01T08:00:00Z")
        self.chair = self.log_in(CHAIR)
        self.sessions["Ben"] = self.log_in("ben@example.com")
        trip = self.walk(5, "2027-03-28T09:00:00Z")
        self.signup("Ben", trip)
        self.mail()
        self.set_time("2027-03-26T09:00:00Z")
        self.assertIn("Sunday 28 March 10:00", self.mail()[0]["body"])

    def test_not_sent_after_start(self):
        trip = self.walk(5)
        self.signup("Ben", trip)
        self.mail()
        self.set_time("2027-05-15T09:00:00Z")
        self.assertEqual(self.mail(), [])


class Rules(ClubTest):
    def setUp(self):
        super().setUp()
        self.add("Ana", "Ben", "Cat", "Dan")

    def test_over_full_is_not_refilled(self):  # example 8
        trip = self.walk(3)
        for name in ("Ben", "Cat", "Dan", "Ana"):
            self.signup(name, trip)
        self.call("PATCH", f"/trips/{trip}", self.chair, {"places": 1})
        self.assertEqual(self.view(trip)["places_taken"], 3)
        self.dropout("Ben", trip)
        self.assertEqual(self.names(trip, "waiting"), ["Ana"])

    def test_guest_rename_and_repeat_signup(self):  # example 16
        trip = self.walk(3)
        self.signup("Dan", trip, guest_name="Jo")
        self.mail()
        self.signup("Dan", trip, guest_name="Joe Bloggs")
        sent = self.mail()
        self.assertIn("Joe Bloggs", sent[0]["body"])
        self.signup("Dan", trip, guest_name="Joe Bloggs")
        self.signup("Dan", trip)
        self.assertEqual(self.mail(), [])
        self.assertEqual(self.view(trip)["places_taken"], 2)

    def test_more_places(self):  # example 28
        trip = self.walk(1)
        self.signup("Dan", trip)
        self.signup("Ana", trip, guest_name="A")
        self.signup("Ben", trip)
        self.signup("Cat", trip, guest_name="C")
        self.call("PATCH", f"/trips/{trip}", self.chair, {"places": 4})
        self.assertEqual(self.names(trip), ["Dan", "Ana", "Ben"])
        self.assertEqual(self.names(trip, "waiting"), ["Cat"])

    def test_what_members_see(self):
        trip = self.walk(3)
        self.signup("Ana", trip)
        self.signup("Ben", trip, guest_name="Secret")
        self.assertEqual(self.view(trip, "Ana")["going"], ["Ben S. + guest"])
        outsider = self.view(trip, "Cat")
        self.assertNotIn("going", outsider)
        self.assertNotIn("07-", str(self.view(trip, "Ana")))

    def test_log(self):  # example 29
        trip = self.walk(3)
        self.call("PATCH", f"/trips/{trip}", self.chair, {"starts_at": "2027-05-15T10:00:00Z"})
        self.call("POST", f"/trips/{trip}/signup", self.chair, {"member_id": self.ids["Ana"]})
        last = self.call("GET", "/log", self.chair)["log"][-1]
        self.assertEqual((last["by"], last["member"], last["action"], last["trip_id"]),
                         (CHAIR, "ana@example.com", "signup", trip))
        self.call("GET", "/log", self.sessions["Ana"], status=403)
        self.signup("Ben", trip, 403, member_id=self.ids["Ana"])

    def test_cancel(self):  # example 30
        trip = self.walk(1)
        self.signup("Ana", trip)
        self.signup("Ben", trip)
        self.mail()
        self.call("POST", f"/trips/{trip}/cancel", self.chair)
        self.assertEqual(self.kinds(self.mail()), [("ana", "cancelled"), ("ben", "cancelled")])
        self.assertTrue(self.call("GET", "/trips", self.chair)["trips"][0]["cancelled"])
        self.signup("Cat", trip, 409)
        self.set_time("2027-05-16T08:00:00Z")
        self.assertEqual(self.mail(), [])
        self.assertEqual(self.call("GET", "/trips", self.chair)["trips"], [])
        self.assertEqual(len(self.call("GET", "/trips?past=true", self.chair)["trips"]), 1)


class Mail(ClubTest):
    def setUp(self):
        super().setUp()
        self.add("Priya", "Tom")

    def test_stale_news_is_thrown_away(self):  # example 17
        trip = self.walk(1)
        self.signup("Tom", trip)
        self.signup("Priya", trip)
        self.mail()
        self.break_mail()
        self.dropout("Tom", trip)
        self.set_time("2027-05-01T09:00:00Z")
        self.dropout("Priya", trip)
        self.mend_mail()
        self.assertEqual(self.kinds(self.mail()), [("priya", "dropped_out"), ("tom", "dropped_out")])

    def test_failures(self):  # example 18
        self.mail()
        self.break_mail()
        self.call("POST", "/login/request", body={"email": "tom@example.com"})
        failures = self.call("GET", "/mail/failures", self.chair)["failures"]
        self.assertEqual(failures[0]["to"], "tom@example.com")
        self.assertNotIn("token=", str(failures))
        self.set_time("2027-05-02T08:00:01Z")
        self.assertFalse(self.call("GET", "/mail/failures", self.chair)["failures"][0]["retrying"])
        self.mend_mail()
        self.assertEqual(self.mail(), [])

    def test_templates_match_the_original_wording(self):
        import os
        from club import templates
        for kind, wording in templates.DEFAULTS.items():
            with open(os.path.join(templates.FOLDER, f"{kind}.txt"), encoding="utf-8") as handle:
                self.assertEqual(handle.read(), wording, kind)


class Accounts(ClubTest):
    def test_link_limit(self):  # example 26
        self.add("Tom")
        self.set_time("2027-05-02T10:00:00Z")
        self.mail()
        for minute in ("00", "10", "20", "30"):
            self.set_time(f"2027-05-02T10:{minute}:00Z")
            self.call("POST", "/login/request", body={"email": " TOM@Example.com "})
        self.assertEqual(len(self.mail()), 3)
        self.set_time("2027-05-02T11:01:00Z")
        self.call("POST", "/login/request", body={"email": "tom@example.com"})
        self.assertEqual(len(self.mail()), 1)

    def test_first_organiser(self):  # examples 19 and 21
        self.add("Ana")
        trip = self.walk(3)
        self.call("POST", f"/trips/{trip}/signup", self.chair, {})
        self.assertEqual(self.view(trip)["going"][0]["name"], CHAIR)
        self.signup("Ana", trip)
        self.assertEqual(self.view(trip, "Ana")["going"], ["Organiser"])
        from club.app import App
        App(self.data, "secretary@club.org").db.conn.close()
        members = self.call("GET", "/members", self.chair)["members"]
        self.assertNotIn("secretary@club.org", [m["email"] for m in members])
        self.call("DELETE", "/members/1", self.chair, status=409)

    def test_change_email_and_rejoin(self):  # examples 22 and 23
        self.add("Ana")
        path = f"/members/{self.ids['Ana']}"
        self.call("POST", "/login/request", body={"email": "ana@example.com"})
        token = self.mail()[-1]["body"].split("token=")[1].split()[0]
        self.call("PATCH", path, self.chair, {"email": "ana@new.com"})
        self.call("POST", "/login", body={"token": token}, status=401)
        self.call("GET", "/trips", self.sessions["Ana"])
        self.call("DELETE", path, self.chair)
        reply = self.call("POST", "/members", self.chair,
                          {"email": "ANA@new.com", "name": "Ana Jones", "phone": "1"}, 201)
        self.assertEqual(reply["id"], self.ids["Ana"])
        self.call("GET", "/trips", self.sessions["Ana"], status=401)

    def test_erase(self):  # example 24
        self.add("Tom")
        trip = self.walk(3)
        self.signup("Tom", trip, guest_name="Gail")
        path = f"/members/{self.ids['Tom']}"
        self.set_time("2027-05-16T08:00:00Z")
        self.chair = self.log_in(CHAIR)
        self.call("POST", path + "/erase", self.chair, status=409)
        self.call("DELETE", path, self.chair)
        self.call("POST", path + "/erase", self.chair)
        shown = str(self.view(trip)) + str(self.call("GET", "/log", self.chair))
        for gone in ("Tom", "tom@", "Gail"):
            self.assertNotIn(gone, shown)
        self.assertIn("Former member", shown)
        self.add("Tom")

    def test_switched_off_contact(self):  # example 25
        self.add("Margaret", organiser=True)
        self.add("Ben")
        trip = self.call("POST", "/trips", self.sessions["Margaret"],
                         {"title": "Hill Walk", "starts_at": WALK, "places": 2}, 201)["id"]
        self.call("DELETE", f"/members/{self.ids['Margaret']}", self.chair)
        self.signup("Ben", trip)
        self.before(3)
        self.mail()
        self.dropout("Ben", trip)
        sent = self.mail()
        notice = next(m for m in sent if m["kind"] == "late_dropout")
        self.assertEqual((notice["to"], notice["reply_to"]), (CHAIR, [CHAIR]))


if __name__ == "__main__":
    unittest.main()
