from support import AFTER, LATE, START, ClubTest


class GuestOff(ClubTest):
    def setUp(self):
        super().setUp()
        self.ann, self.bo, self.cy, self.dee = self.members("Ann Lee", "Bo Ray", "Cy Dee", "Dee Fox")
        self.walk = self.trip(places=4)
        self.url = f"/trips/{self.walk}"

    def off(self, who, **body):
        return self.call("POST", f"{self.url}/guest/remove", body, who=who)

    def booking(self, member):
        return self.office.record.trips[self.walk].booking_of(member)

    def test_going_member_keeps_place_as_one(self):
        self.join(self.walk, self.ann, guest="Gus")
        self.assertEqual(self.off(self.ann), (200, {"status": "going"}))
        b = self.booking(self.ann)
        self.assertEqual((b.guest_name, b.seats), (None, 1))
        self.assertEqual(self.ok("GET", self.url)["places_taken"], 1)

    def test_waiting_member_keeps_position(self):
        self.join(self.walk, self.ann, guest="Gus")
        self.join(self.walk, self.bo, guest="Bea")
        self.join(self.walk, self.cy)
        self.join(self.walk, self.dee)
        self.assertEqual(self.standing(self.walk, self.cy), {"status": "waiting", "position": 1})
        self.assertEqual(self.standing(self.walk, self.dee), {"status": "waiting", "position": 2})
        self.join(self.walk, self.dee, guest="Dot")
        self.assertEqual(self.off(self.dee), (200, {"status": "waiting", "position": 2}))
        self.assertEqual(self.booking(self.dee).seats, 1)

    def test_freed_place_passes_on(self):
        self.join(self.walk, self.ann, guest="Gus")
        self.join(self.walk, self.bo, guest="Bea")
        self.join(self.walk, self.cy)
        self.assertEqual(self.standing(self.walk, self.cy)["status"], "waiting")
        self.off(self.ann)
        self.assertEqual(self.standing(self.walk, self.cy)["status"], "going")
        self.assertIn("cy", self.mailed("moved"))

    def test_waiting_with_pair_gets_place_when_guest_taken_off(self):
        self.join(self.walk, self.ann, guest="Gus")
        self.join(self.walk, self.bo, guest="Bea")
        self.join(self.walk, self.cy, guest="Cass")
        self.assertEqual(self.standing(self.walk, self.cy)["status"], "waiting")
        self.ok("PATCH", self.url, {"places": 5})
        self.assertEqual(self.standing(self.walk, self.cy)["status"], "offered")
        self.assertEqual(self.off(self.cy), (200, {"status": "going"}))

    def test_refusals(self):
        self.assertEqual(self.off(self.ann)[0], 409)               # no booking
        self.join(self.walk, self.ann)
        self.assertEqual(self.off(self.ann)[0], 409)               # no guest
        self.assertEqual(self.call("POST", "/trips/99/guest/remove", {}, who=self.ann)[0], 404)
        self.assertEqual(self.call("POST", f"{self.url}/guest/remove", {"member_id": 99})[0], 404)
        self.assertEqual(self.off(self.ann, member_id=True)[0], 400)
        self.assertEqual(self.off(self.ann, member_id=self.bo)[0], 403)
        self.assertTrue(self.refused(409, "POST", f"{self.url}/guest/remove", {}, who=self.bo))

    def test_cancelled_and_started(self):
        self.join(self.walk, self.ann, guest="Gus")
        self.ok("POST", f"{self.url}/cancel", {})
        self.assertEqual(self.off(self.ann)[0], 409)
        self.ok("POST", f"{self.url}/restore", {})
        self.assertEqual(self.booking(self.ann).guest_name, "Gus")
        self.at(AFTER)
        self.assertEqual(self.off(self.ann)[0], 409)
        self.assertEqual(self.booking(self.ann).guest_name, "Gus")

    def test_works_after_signups_close_and_in_late_window(self):
        self.join(self.walk, self.ann, guest="Gus")
        self.join(self.walk, self.bo, guest="Bea")
        self.join(self.walk, self.cy)
        (self.data / "config.json").write_text('{"signup_closes_hours": 48}')
        self.open()
        self.at(LATE)
        self.assertEqual(self.off(self.ann), (200, {"status": "going"}))
        self.assertTrue(self.office.record.trips[self.walk].booking_of(self.ann))

    def test_organiser_for_someone_gets_mail_and_log_member_not(self):
        self.join(self.walk, self.ann, guest="Gus")
        before = len(self.ok("GET", "/log")["log"])
        self.assertEqual(self.off(1, member_id=self.ann), (200, {"status": "going"}))
        mails = self.mails("guest_off")
        self.assertEqual(self.mailed("guest_off"), ["ann"])
        self.assertIn("Gus", mails[0]["body"])
        self.assertIn("Peak walk", mails[0]["body"])
        self.assertEqual(len(self.ok("GET", "/log")["log"]), before + 1)
        self.assertEqual(self.off(1, member_id=self.ann)[0], 409)
        self.assertEqual(len(self.mails("guest_off")), 1)
        self.assertEqual(len(self.ok("GET", "/log")["log"]), before + 2)      # the refusal is logged too

    def test_own_guest_sends_a_copy_to_nobody_else(self):
        self.join(self.walk, self.ann, guest="Gus")
        sent = len(self.mails())
        self.off(self.ann)
        self.assertEqual(self.mailed("guest_off"), ["ann"])        # her own copy (Change 87), nobody else
        self.assertEqual(len(self.mails()), sent + 1)

    def test_organiser_on_own_booking_gets_a_copy(self):
        self.join(self.walk, 1, guest="Gus")
        self.off(1)
        self.assertEqual(self.mailed("guest_off"), ["boss"])

    def test_costs_shared_without_the_guest(self):
        self.join(self.walk, self.ann, guest="Gus")
        self.join(self.walk, self.bo)
        self.ok("POST", f"{self.url}/costs", {"description": "Hut", "amount": "9"}, who=self.bo)
        self.off(self.ann)
        self.at(AFTER)
        self.ok("POST", f"{self.url}/settle")
        shares = self.ok("GET", f"{self.url}/settlement")["shares"]
        self.assertEqual(sorted(s["owes_pence"] for s in shares), [450, 450])

    def test_another_guest_later_knows_nothing_of_the_first(self):
        self.join(self.walk, self.ann, guest="Gus")
        self.ok("POST", f"{self.url}/signup", {"guest_name": "Gus", "guest_diet": "vegan",
                                              "guest_allergies": ["nuts"]}, who=self.ann)
        self.off(self.ann)
        self.join(self.walk, self.ann, guest="Hal")
        b = self.booking(self.ann)
        self.assertEqual((b.guest_name, b.guest_diet, b.guest_allergies, b.guest_absent),
                         ("Hal", "none", [], False))

    def test_kit_of_guest_is_freed(self):
        self.ok("PATCH", self.url, {"kit": [{"name": "Rope", "count": 5}]})
        self.join(self.walk, self.ann, guest="Gus")
        self.ok("PUT", f"{self.url}/kit/Rope", {"count": 2}, who=self.ann) \
            if self.call("PUT", f"{self.url}/kit/Rope", {"count": 2}, who=self.ann)[0] == 200 else None
        self.off(self.ann)
        taken = self.office.record.trips[self.walk].kit_taken
        for who in taken.values():
            self.assertLessEqual(who.get(self.ann, 0), 1)

    def test_restored_trip_does_not_bring_guest_back(self):
        self.join(self.walk, self.ann, guest="Gus")
        self.off(self.ann)
        self.ok("POST", f"{self.url}/cancel", {})
        self.ok("POST", f"{self.url}/restore", {})
        self.assertIsNone(self.booking(self.ann).guest_name)
