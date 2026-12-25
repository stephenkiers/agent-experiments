from support import START, ClubTest


class GroupSignup(ClubTest):
    def setUp(self):
        super().setUp()
        self.ann, self.bo, self.cy, self.dee, self.eve = self.members("Ann Lee", "Bo Ray", "Cy Dee", "Dee Fox", "Eve Moss")
        self.walk = self.trip(places=3)
        self.url = f"/trips/{self.walk}/signups"

    def group(self, people, who=1, **more):
        return self.call("POST", self.url, {"people": people, **more}, who=who)

    def ids(self, *members):
        return [{"member_id": m} for m in members]

    def test_in_order_with_waiting(self):
        status, reply = self.group(self.ids(self.ann, self.bo, self.cy, self.dee, self.eve))
        self.assertEqual(status, 200)
        self.assertEqual(reply["results"], [
            {"member_id": self.ann, "status": "going"}, {"member_id": self.bo, "status": "going"},
            {"member_id": self.cy, "status": "going"},
            {"member_id": self.dee, "status": "waiting", "position": 1},
            {"member_id": self.eve, "status": "waiting", "position": 2}])
        self.assertEqual(sorted(self.mailed("booked")), ["ann", "bo", "cy"])
        self.assertEqual(sorted(self.mailed("waiting")), ["dee", "eve"])

    def test_guests_and_a_pair_that_does_not_fit(self):
        self.join(self.walk, self.ann)
        status, reply = self.group([{"member_id": self.bo, "guest_name": "Gus", "guest_diet": "vegan"},
                                    {"member_id": self.cy, "guest_name": "Cass"}])
        self.assertEqual([r["status"] for r in reply["results"]], ["going", "waiting"])
        b = self.office.record.trips[self.walk].booking_of(self.bo)
        self.assertEqual((b.guest_name, b.guest_diet), ("Gus", "vegan"))

    def test_existing_booking_kept_exactly(self):
        self.join(self.walk, self.ann)
        _, reply = self.group([{"member_id": self.ann, "guest_name": "Gus", "bed": False}, {"member_id": self.bo}])
        self.assertEqual(reply["results"][0], {"member_id": self.ann, "status": "going"})
        b = self.office.record.trips[self.walk].booking_of(self.ann)
        self.assertEqual((b.guest_name, b.bed), (None, True))
        self.assertEqual(self.mailed("booked"), ["bo"])

    def test_waiting_position_is_final(self):
        self.join(self.walk, self.ann)
        self.join(self.walk, self.bo)
        self.join(self.walk, self.cy)
        self.join(self.walk, self.dee)          # waiting 1
        _, reply = self.group(self.ids(self.dee, self.eve))
        self.assertEqual(reply["results"], [{"member_id": self.dee, "status": "waiting", "position": 1},
                                            {"member_id": self.eve, "status": "waiting", "position": 2}])

    def test_all_or_none(self):
        before = len(self.ok("GET", "/log")["log"])
        status, reply = self.group(self.ids(self.ann, self.bo, self.cy, self.dee), all_or_none=True)
        self.assertEqual(status, 409)
        self.assertIn("Dee Fox", reply["message"])
        self.assertEqual(self.office.record.trips[self.walk].going, [])
        self.assertEqual(self.mails("booked"), [])
        self.assertEqual(len(self.ok("GET", "/log")["log"]), before + 1)      # one entry, refused
        before += 1
        status, reply = self.group(self.ids(self.ann, self.bo, self.cy), all_or_none=True)
        self.assertEqual(status, 200)
        self.assertEqual([r["status"] for r in reply["results"]], ["going"] * 3)

    def test_all_or_none_ignores_people_already_booked_and_names_first(self):
        self.join(self.walk, self.ann)
        self.join(self.walk, self.bo)
        self.join(self.walk, self.cy)
        self.join(self.walk, self.dee)       # waiting, already booked
        status, reply = self.group(self.ids(self.dee, self.ann, self.eve), all_or_none=True)
        self.assertEqual(status, 409)
        self.assertIn("Eve Moss", reply["message"])
        self.assertEqual(self.standing(self.walk, self.dee), {"status": "waiting", "position": 1})
        self.assertEqual(self.group(self.ids(self.dee, self.ann), all_or_none=True)[0], 200)

    def test_together(self):
        self.group(self.ids(self.ann, self.bo, self.cy), together=True)
        hut = self.office.record.trips[self.walk].hut
        self.assertEqual([sorted(g) for g in hut.groups], [sorted([self.ann, self.bo, self.cy])])
        solo = self.trip(places=3, starts_at="2027-05-12T08:00:00Z")
        self.call("POST", f"/trips/{solo}/signups", {"people": self.ids(self.ann), "together": True})
        self.assertFalse(self.office.record.trips[solo].hut and self.office.record.trips[solo].hut.groups)

    def test_caller_may_be_in_list_and_gets_no_mail(self):
        self.group(self.ids(1, self.ann))
        self.assertEqual(self.mailed("booked"), ["ann"])
        self.assertEqual(self.standing(self.walk, 1)["status"], "going")

    def test_log_one_entry_per_new_member(self):
        self.join(self.walk, self.ann)
        before = len(self.ok("GET", "/log")["log"])
        self.group(self.ids(self.ann, self.bo, self.cy))
        entries = self.ok("GET", "/log")["log"][before:]
        self.assertEqual([(e["action"], e["member"], e["trip_id"]) for e in entries],
                         [("signed up a member", "bo@example.org", self.walk),
                          ("signed up a member", "cy@example.org", self.walk)])

    def test_bad_requests_do_nothing(self):
        for people in ([], "x", None, self.ids(*range(1, 32)) , [5], [{"member_id": "2"}], [{"member_id": True}],
                       [{}], self.ids(self.ann, self.ann), self.ids(99), [{"member_id": self.ann, "bed": "yes"}],
                       [{"member_id": self.ann, "guest_diet": "carnivore", "guest_name": "G"}],
                       [{"member_id": self.ann, "guest_name": 5}]):
            status, reply = self.call("POST", self.url, {"people": people})
            self.assertEqual(status, 400, people)
            self.assertTrue(reply["message"])
        self.assertEqual(self.call("POST", self.url, {})[0], 400)
        self.assertEqual(self.call("POST", self.url, {"people": self.ids(self.ann), "together": "yes"})[0], 400)
        self.assertEqual(self.call("POST", self.url, {"people": self.ids(self.ann), "all_or_none": 1})[0], 400)
        self.assertEqual(self.office.record.trips[self.walk].going, [])
        self.assertEqual(self.mails("booked"), [])

    def test_thirty_is_allowed(self):
        big = self.trip(places=40, starts_at="2027-05-12T08:00:00Z")
        crowd = [self.member(f"Pat{i} Q{i}") for i in range(25)] + [self.ann, self.bo, self.cy, self.dee, self.eve]
        status, reply = self.call("POST", f"/trips/{big}/signups", {"people": self.ids(*crowd)})
        self.assertEqual((status, len(reply["results"])), (200, 30))

    def test_who_and_where(self):
        self.assertEqual(self.group(self.ids(self.ann), who=self.ann)[0], 403)
        self.assertEqual(self.call("POST", "/trips/99/signups", {"people": self.ids(self.ann)})[0], 404)
        self.ok("POST", f"/trips/{self.walk}/cancel")
        status, reply = self.group(self.ids(self.ann))
        self.assertEqual(status, 409)
        self.assertTrue(reply["message"])
        self.ok("POST", f"/trips/{self.walk}/restore")
        self.at("2027-05-01T10:00:00Z")
        self.assertEqual(self.group(self.ids(self.ann))[0], 409)


class Clashes(GroupSignup):
    config = {"one_trip_at_a_time": True}

    def test_refused_one_does_not_stop_others(self):
        clash = self.trip(places=5, title="Same time")
        self.join(clash, self.bo)
        status, reply = self.group(self.ids(self.ann, self.bo, self.cy))
        self.assertEqual(status, 200)
        r = reply["results"]
        self.assertEqual([x["status"] for x in r], ["going", "refused", "going"])
        self.assertIn("same day", r[1]["message"])
        self.assertEqual(len([e for e in self.ok("GET", "/log")["log"] if e["action"] == "signed up a member"]), 2)
        self.assertNotIn("bo", self.mailed("booked"))

    def test_all_or_none_refused_person(self):
        clash = self.trip(places=5, title="Same time")
        self.join(clash, self.bo)
        status, reply = self.group(self.ids(self.ann, self.bo), all_or_none=True)
        self.assertEqual(status, 409)
        self.assertIn("Bo Ray", reply["message"])
        self.assertEqual(self.office.record.trips[self.walk].going, [])

