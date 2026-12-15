from tests.helpers import ClubTest


class SignupTests(ClubTest):
    def test_full_trip_waits_and_first_waiting_is_promoted(self):
        trip = self.add_trip(places=1)
        a, sa = self.add_member("Ann Archer")
        b, sb = self.add_member("Bob Brown")
        c, sc = self.add_member("Cy Clark")
        self.assertEqual(self.signup(trip, sa)["status"], "going")
        self.assertEqual(self.signup(trip, sb), {"status": "waiting", "position": 1})
        self.assertEqual(self.signup(trip, sc), {"status": "waiting", "position": 2})
        self.assertEqual(self.signup(trip, sb), {"status": "waiting", "position": 1})  # repeat
        self.dropout(trip, sa)
        self.assertEqual(self.trip(trip)["places_taken"], 1)
        self.assertEqual([p["member_id"] for p in self.trip(trip)["going"]], [b])
        self.assertEqual(len(self.mails("bob@example.com", "promoted")), 1)
        self.assertEqual(self.signup(trip, sc)["position"], 1)

    def test_dropout_when_not_signed_up_is_harmless(self):
        trip = self.add_trip()
        _, s = self.add_member("Ann Archer")
        self.dropout(trip, s, expect=200)

    def test_guest_takes_a_place_and_waits_with_the_member(self):
        trip = self.add_trip(places=2)
        _, sa = self.add_member("Ann Archer")
        _, sb = self.add_member("Bob Brown")
        self.assertEqual(self.signup(trip, sa)["status"], "going")
        self.assertEqual(self.signup(trip, sb, guest_name="Gail")["status"], "waiting")
        self.assertEqual(self.trip(trip)["places_taken"], 1)

    def test_guest_passed_over_keeps_first_in_line(self):
        trip = self.add_trip(places=2)
        _, sa = self.add_member("Ann Archer")
        _, sb = self.add_member("Bob Brown")
        bid = self.call("GET", "/me", None, sb)[1]["id"]
        _, sc = self.add_member("Cy Clark")
        _, sd = self.add_member("Di Dunn")
        self.signup(trip, sa)
        self.signup(trip, sc)                                   # full: 2 going
        self.assertEqual(self.signup(trip, sb, guest_name="G")["position"], 1)
        self.assertEqual(self.signup(trip, sd)["position"], 2)
        self.dropout(trip, sa)                                  # one place: Bob needs two
        view = self.trip(trip)
        self.assertEqual([w["member_id"] for w in view["waiting"]], [bid])
        self.assertEqual(len(view["going"]), 2)                 # Cy and Di
        self.assertEqual(self.signup(trip, sb, guest_name="G")["position"], 1)

    def test_guest_added_later_refused_on_full_trip(self):
        trip = self.add_trip(places=1)
        _, sa = self.add_member("Ann Archer")
        self.signup(trip, sa)
        status, reply = self.call("POST", f"/trips/{trip}/signup", {"guest_name": "G"}, sa)
        self.assertEqual(status, 409)
        self.assertIn("error", reply)
        self.assertEqual(self.trip(trip)["places_taken"], 1)

    def test_guest_added_later_when_room_and_guest_only_dropout(self):
        trip = self.add_trip(places=3)
        _, sa = self.add_member("Ann Archer")
        self.signup(trip, sa)
        self.signup(trip, sa, guest_name="Gail")
        self.assertEqual(self.trip(trip)["places_taken"], 2)
        self.dropout(trip, sa, guest_only=True)
        view = self.trip(trip, sa)
        self.assertEqual((view["places_taken"], view["my_status"]), (1, "going"))

    def test_started_and_cancelled_trips_refuse(self):
        trip = self.add_trip()
        _, sa = self.add_member("Ann Archer")
        self.signup(trip, sa)
        self.set_time("2027-05-01T08:00:00Z")
        self.assertEqual(self.signup(trip, sa, expect=409)["error"][:5], "That ")
        self.dropout(trip, sa, expect=409)
        self.assertEqual(self.trip(trip)["places_taken"], 1)  # still shown as going
        other = self.add_trip(starts_at="2027-06-01T08:00:00Z")
        self.call("POST", f"/trips/{other}/cancel", {"reason": "rain"}, self.boss, 200)
        self.signup(other, sa, expect=409)

    def test_member_cannot_act_for_someone_else(self):
        trip = self.add_trip()
        b, _ = self.add_member("Bob Brown")
        _, sa = self.add_member("Ann Archer")
        self.signup(trip, sa, expect=403, member_id=b)
        self.signup(trip, self.boss, member_id=b)
        self.assertEqual(len(self.mails("bob@example.com", "signed_up")), 1)
        self.assertIn("boss", self.mails("bob@example.com", "signed_up")[0]["body"])

    def test_over_full_after_cut_keeps_everyone_and_blocks_promotion(self):
        trip = self.add_trip(places=3)
        sessions = [self.add_member(n)[1] for n in ("Ann Archer", "Bob Brown", "Cy Clark")]
        _, sd = self.add_member("Di Dunn")
        for s in sessions:
            self.signup(trip, s)
        self.signup(trip, sd)
        self.call("PATCH", f"/trips/{trip}", {"places": 1}, self.boss, 200)
        self.assertEqual(self.trip(trip)["places_taken"], 3)
        self.dropout(trip, sessions[0])
        self.assertEqual(self.trip(trip, sd)["my_status"], "waiting")
        self.call("PATCH", f"/trips/{trip}", {"places": 3}, self.boss, 200)
        self.assertEqual(self.trip(trip, sd)["my_status"], "going")

    def test_removed_member_frees_places(self):
        trip = self.add_trip(places=1)
        a, sa = self.add_member("Ann Archer")
        _, sb = self.add_member("Bob Brown")
        self.signup(trip, sa)
        self.signup(trip, sb)
        self.call("DELETE", f"/members/{a}", None, self.boss, 200)
        self.assertEqual(self.trip(trip, sb)["my_status"], "going")
        self.call("GET", "/trips", None, sa, 401)
        self.assertEqual(self.mails("ann@example.com", "dropped_out"), [])


class VisibilityTests(ClubTest):
    def test_who_sees_what(self):
        trip = self.add_trip(places=3)
        _, sa = self.add_member("Mary O'Brien", phone="0123")
        _, sb = self.add_member("Bob Brown")
        _, sc = self.add_member("Cy Clark")
        self.signup(trip, sa, guest_name="Pat")
        self.signup(trip, sb)
        self.assertEqual(self.trip(trip, sb)["going"], ["Mary O. + guest"])
        outsider = self.trip(trip, sc)
        self.assertNotIn("going", outsider)
        self.assertEqual(outsider["places_taken"], 3)
        organiser = self.trip(trip)
        self.assertEqual(organiser["going"][0]["phone"], "0123")
        self.assertEqual(organiser["going"][0]["guest_name"], "Pat")
        self.assertNotIn("0123", str(self.trip(trip, sb)))
