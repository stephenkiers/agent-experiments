import json

from support import START, ClubTest


class CloseByHand(ClubTest):
    def setUp(self):
        super().setUp()
        self.ann, self.bo, self.cy, self.dee, self.lee = self.members("Ann Lee", "Bo Ray", "Cy Dee", "Dee Fox", "Lea Ode")
        self.walk = self.trip(places=3)
        self.url = f"/trips/{self.walk}"
        self.join(self.walk, self.lee)
        self.ok("PUT", f"{self.url}/leader", {"member_id": self.lee})

    def close(self, who=1, **body):
        return self.call("POST", f"{self.url}/signups/close", body, who=who)

    def reopen(self, who=1):
        return self.call("POST", f"{self.url}/signups/open", {}, who=who)

    def view(self, who=None):
        return self.ok("GET", self.url, who=who or 1)

    def test_fields_default_and_toggle(self):
        v = self.view()
        self.assertEqual((v["signups_closed"], v["closed_reason"]), (False, None))
        self.assertEqual(self.close(reason="  Hut has rung "), (200, {}))
        v = self.view(self.ann)
        self.assertEqual((v["signups_closed"], v["closed_reason"]), (True, "Hut has rung"))
        row = [t for t in self.ok("GET", "/trips", who=self.ann)["trips"] if t["id"] == self.walk][0]
        self.assertEqual((row["signups_closed"], row["closed_reason"]), (True, "Hut has rung"))
        self.assertEqual(self.reopen(), (200, {}))
        v = self.view()
        self.assertEqual((v["signups_closed"], v["closed_reason"]), (False, None))

    def test_leader_and_organisers_only(self):
        self.assertEqual(self.close(who=self.ann)[0], 403)
        self.assertEqual(self.reopen(who=self.ann)[0], 403)
        self.assertEqual(self.close(who=self.lee)[0], 200)
        self.assertTrue(self.view()["signups_closed"])
        self.assertEqual(self.reopen(who=self.lee)[0], 200)
        self.assertFalse(self.view()["signups_closed"])
        self.assertEqual(self.call("POST", "/trips/99/signups/close", {})[0], 404)
        self.assertEqual(self.call("POST", "/trips/99/signups/open", {})[0], 404)

    def test_reason_rules(self):
        for bad in ("", "   ", "a" * 201, "one\ntwo", 5, True, ["x"]):
            status, reply = self.close(reason=bad)
            self.assertEqual(status, 400, bad)
            self.assertTrue(reply["message"])
        self.assertFalse(self.view()["signups_closed"])
        self.assertEqual(self.close(reason="a" * 200)[0], 200)
        self.reopen()
        self.assertEqual(self.close(reason=None), (200, {}))
        self.assertIsNone(self.view()["closed_reason"])

    def test_closing_again_and_opening_again(self):
        self.assertEqual(self.reopen(), (200, {}))                 # not closed: nothing
        before = len(self.ok("GET", "/log")["log"])
        mails = len(self.mails())
        self.close(reason="Full soon")
        self.close(reason="Full soon")
        self.close()                                              # no reason: left alone
        self.close(reason=None)
        self.assertEqual(self.view()["closed_reason"], "Full soon")
        self.assertEqual(len(self.ok("GET", "/log")["log"]), before + 1)
        self.close(reason="Hut is full")
        self.assertEqual(self.view()["closed_reason"], "Hut is full")
        self.assertEqual(len(self.ok("GET", "/log")["log"]), before + 2)
        self.reopen()
        self.reopen()
        self.assertEqual(len(self.ok("GET", "/log")["log"]), before + 3)
        self.assertEqual(len(self.mails()), mails)

    def test_cancelled_or_started(self):
        self.ok("POST", f"{self.url}/cancel", {})
        for status, reply in (self.close(), self.reopen(), self.close(reason="x")):
            self.assertEqual(status, 409)
            self.assertTrue(reply["message"])
        self.ok("POST", f"{self.url}/restore", {})
        self.at("2027-05-01T10:00:00Z")
        self.assertEqual(self.close()[0], 409)
        self.assertEqual(self.reopen()[0], 409)

    def test_signup_refused_with_reason_for_everyone(self):
        self.join(self.walk, self.ann)
        self.close(reason="Hut has rung")
        status, reply = self.call("POST", f"{self.url}/signup", {}, who=self.bo)
        self.assertEqual(status, 409)
        self.assertIn("Hut has rung", reply["message"])
        status, reply = self.call("POST", f"{self.url}/signup", {"member_id": self.bo})
        self.assertEqual(status, 409)
        self.assertIn("Hut has rung", reply["message"])
        self.assertEqual(self.office.record.trips[self.walk].booking_of(self.bo), None)
        self.reopen()
        self.join(self.walk, self.bo)

    def test_without_reason_message_still_plain(self):
        self.close()
        status, reply = self.call("POST", f"{self.url}/signup", {}, who=self.bo)
        self.assertEqual(status, 409)
        self.assertTrue(reply["message"])

    def test_waiting_stay_and_get_passed_on(self):
        self.join(self.walk, self.ann)
        self.join(self.walk, self.bo)
        self.join(self.walk, self.cy)           # waiting
        self.close()
        self.leave(self.walk, self.ann)
        self.assertEqual(self.standing(self.walk, self.cy), {"status": "going"})
        self.assertIn("cy", self.mailed("moved"))

    def test_no_guest_added_while_closed(self):
        self.join(self.walk, self.ann)
        self.close()
        status, reply = self.call("POST", f"{self.url}/signup", {"guest_name": "Gus"}, who=self.ann)
        self.assertEqual(status, 409)
        self.assertEqual(self.office.record.trips[self.walk].booking_of(self.ann).guest_name, None)
        self.assertEqual(self.call("POST", f"{self.url}/signup", {}, who=self.ann)[0], 200)     # no change: fine
        self.reopen()
        self.join(self.walk, self.ann, guest="Gus")

    def test_group_and_transfer_refused_too(self):
        other = self.trip(places=5, starts_at="2027-05-12T08:00:00Z", title="Later")
        self.join(self.walk, self.ann)
        self.close()
        status, reply = self.call("POST", f"{self.url}/signups", {"people": [{"member_id": self.bo}]})
        self.assertEqual(status, 200)
        self.assertEqual(reply["results"][0]["status"], "refused")
        status, reply = self.call("POST", f"{self.url}/signups", {"people": [{"member_id": self.bo}],
                                                                  "all_or_none": True})
        self.assertEqual(status, 409)
        self.join(other, self.cy)
        self.ok("POST", f"/trips/{other}/signups/close", {})
        self.assertEqual(self.call("POST", f"{self.url}/transfer", {"to": other}, who=self.ann)[0], 409)
        self.assertEqual(self.call("POST", f"/trips/{other}/transfer", {"to": self.walk}, who=self.cy)[0], 409)
        self.assertTrue(self.office.record.trips[self.walk].is_going(self.ann))

    def test_use_kept_is_the_one_way_in(self):
        self.ok("PATCH", self.url, {"places_kept": 1})
        self.close()
        self.assertEqual(self.call("POST", f"{self.url}/signup", {"member_id": self.bo})[0], 409)
        status, reply = self.call("POST", f"{self.url}/signup", {"member_id": self.bo, "use_kept": True})
        self.assertEqual((status, reply["status"]), (200, "going"))

    def test_apart_from_the_timed_closing_and_opening_day(self):
        self.ok("PATCH", self.url, {"opens_on": "2027-04-20"})
        before = self.view()
        self.close()
        self.reopen()
        after = self.view()
        for key in ("signup_closes_at", "signup_opens_at", "opens_on"):
            self.assertEqual(before[key], after[key])
        self.close()
        v = self.view()
        self.assertEqual(v["signup_opens_at"], before["signup_opens_at"])
        self.assertEqual(v["signup_closes_at"], before["signup_closes_at"])

    def test_cancel_restore_keeps_it_and_copy_does_not(self):
        self.close(reason="Hut has rung")
        self.ok("POST", f"{self.url}/cancel", {})
        self.ok("POST", f"{self.url}/restore", {})
        v = self.view()
        self.assertEqual((v["signups_closed"], v["closed_reason"]), (True, "Hut has rung"))
        copy = self.ok("POST", f"{self.url}/copy", {"starts_at": "2027-06-01T08:00:00Z", "with": ["arrangements"]})["id"]
        c = self.ok("GET", f"/trips/{copy}")
        self.assertEqual((c["signups_closed"], c["closed_reason"]), (False, None))

    def test_export_and_old_export(self):
        self.close(reason="Hut has rung")
        export = self.ok("GET", "/export")
        [t] = [t for t in export["trips"] if t["id"] == self.walk]
        self.assertEqual((t["signups_closed"], t["closed_reason"]), (True, "Hut has rung"))
        for t in export["trips"]:
            t.pop("signups_closed")
            t.pop("closed_reason")
        source = self.data / "old.json"
        source.write_text(json.dumps(export))
        fresh = self.data / "fresh"
        fresh.mkdir()
        self.data = fresh
        self.set_time("2027-04-01T12:00:00Z")
        self.open(IMPORT_FILE=str(source))
        self.assertFalse(self.office.record.trips[self.walk].signups_closed)
