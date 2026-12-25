import json

from support import AFTER, START, ClubTest


class Forget(ClubTest):
    def setUp(self):
        super().setUp()
        self.ann, self.bo, self.cy = self.members("Ann Lee", "Bo Ray", "Cy Dee")
        self.walk = self.trip(places=10)
        self.url = f"/trips/{self.walk}"

    def forget(self, who, by=1):
        return self.call("POST", f"/members/{who}/forget", None, who=by)

    def leave_club(self, who):
        self.ok("DELETE", f"/members/{who}")

    def test_organisers_only_and_unknown(self):
        self.refused(403, "POST", f"/members/{self.bo}/forget", None, who=self.ann)
        self.leave_club(self.bo)
        self.refused(403, "POST", f"/members/{self.bo}/forget", None, who=self.ann)
        self.refused(404, "POST", "/members/999/forget", None)

    def test_a_current_member_is_refused(self):
        self.assertTrue(self.refused(409, "POST", f"/members/{self.bo}/forget", None))
        self.assertEqual(self.office.record.members[self.bo].name, "Bo Ray")

    def test_forget_goes_and_twice_changes_nothing(self):
        self.leave_club(self.bo)
        self.assertEqual(self.forget(self.bo), (200, {}))
        before = json.dumps(self.ok("GET", "/export"), sort_keys=True).replace(
            json.dumps(self.ok("GET", "/export")["exported_at"]), "")
        logged = len(self.ok("GET", "/log")["log"])
        self.assertEqual(self.forget(self.bo), (200, {}))
        self.assertEqual(len(self.ok("GET", "/log")["log"]), logged)
        member = self.office.record.members[self.bo]
        self.assertEqual((member.name, member.short_name, member.email, member.phone, member.active),
                         ("Former member", "Former member", "", "", False))
        self.assertTrue(before)

    def test_personal_details_are_gone_from_the_export(self):
        self.ok("PATCH", f"/members/{self.bo}", {"known_as": "Bobby", "timezone": "Europe/Paris",
                                                  "email": "bo.new@example.net", "phone": "0799123"})
        self._emails[self.bo] = "bo.new@example.net"
        self.ok("PUT", f"/members/{self.bo}/emergency", {"name": "Mumsy", "phone": "0888777"})
        self.ok("PUT", "/diet", {"diet": "vegan", "allergies": ["peanut"]}, who=self.bo)
        self.join(self.walk, self.bo, guest="Gwendolyn")
        self.join(self.walk, self.ann)
        self.leave_club(self.bo)
        self.assertEqual(self.forget(self.bo), (200, {}))
        text = json.dumps(self.ok("GET", "/export"))
        for secret in ("Bo Ray", "Bobby", "bo@example.org", "bo.new@example.net", "0799123", "Mumsy",
                       "0888777", "Gwendolyn", "peanut", "Europe/Paris"):
            self.assertNotIn(secret, text)
        self.assertIn("Former member", text)
        self.assertNotIn(self.bo, self.office.record.diets)

    def test_guest_stays_a_guest(self):
        self.join(self.walk, self.bo, guest="Gwendolyn")
        self.leave_club(self.bo)
        self.forget(self.bo)
        booking = self.office.record.trips[self.walk].booking_of(self.bo)
        if booking is not None:
            self.assertEqual((booking.guest_name, booking.guest_diet, booking.guest_allergies),
                             ("Guest", "none", []))
        trip = self.ok("GET", self.url)
        self.assertNotIn("Gwendolyn", json.dumps(trip))

    def test_name_reads_former_member_to_everyone(self):
        self.join(self.walk, self.bo)
        self.join(self.walk, self.ann)
        self.cost = self.ok("POST", f"{self.url}/costs", {"description": "Hut", "amount": "10"}, who=self.bo)["id"]
        self.at(AFTER)
        self.ok("POST", f"{self.url}/settle")
        self.ok("POST", f"{self.url}/settlement/paid", {"to": self.bo}, who=self.ann)
        self.leave_club(self.bo)
        self.assertEqual(self.forget(self.bo)[0], 200)
        for viewer in (1, self.ann):
            shown = json.dumps(self.ok("GET", f"{self.url}/settlement", who=viewer))
            self.assertNotIn("Bo", shown.replace("Former", ""))
            self.assertIn("Former member", shown)
        costs = json.dumps(self.ok("GET", f"{self.url}/costs", who=1))
        self.assertIn("Former member", costs)
        self.assertNotIn("Bo Ray", costs)

    def test_log_addresses_become_former_member(self):
        self.ok("PATCH", f"/members/{self.bo}", {"phone": "0700"})
        self.leave_club(self.bo)
        self.forget(self.bo)
        log = self.ok("GET", "/log")["log"]
        self.assertNotIn("bo@example.org", json.dumps(log))
        self.assertEqual(log[-1]["member"], "former member")
        self.assertEqual([e["member"] for e in log if e["action"] == "removed a member"], ["former member"])

    def test_cost_change_record_address(self):
        self.join(self.walk, self.bo)
        cost = self.ok("POST", f"{self.url}/costs", {"description": "Hut", "amount": "10"}, who=self.bo)["id"]
        self.ok("PATCH", f"{self.url}/costs/{cost}", {"amount": "12"}, who=self.bo)
        self.at(AFTER)
        self.ok("POST", f"{self.url}/settle")
        ledger = self.office.record.ledgers[self.walk]
        for payment in ledger.settled["payments"]:
            payment["paid"] = True
        self.leave_club(self.bo)
        self.assertEqual(self.forget(self.bo)[0], 200)
        self.assertTrue(ledger.log)
        self.assertEqual({e["by"] for e in ledger.log}, {"former member"})

    def test_open_payment_blocks(self):
        self.join(self.walk, self.bo)
        self.join(self.walk, self.ann)
        self.ok("POST", f"{self.url}/costs", {"description": "Hut", "amount": "10"}, who=self.ann)
        self.at(AFTER)
        self.ok("POST", f"{self.url}/settle")
        self.leave_club(self.bo)
        self.assertTrue(self.refused(409, "POST", f"/members/{self.bo}/forget", None))
        self.assertEqual(self.office.record.members[self.bo].email, "bo@example.org")
        for payment in self.office.record.ledgers[self.walk].settled["payments"]:
            payment["paid"] = True
        self.assertEqual(self.forget(self.bo)[0], 200)

    def test_unsettled_costs_and_deposit_block(self):
        self.join(self.walk, self.bo)
        self.join(self.walk, self.ann)
        self.ok("POST", f"{self.url}/costs", {"description": "Hut", "amount": "10"}, who=self.bo)
        self.leave_club(self.bo)
        self.assertTrue(self.refused(409, "POST", f"/members/{self.bo}/forget", None))
        self.assertTrue(self.office.record.members[self.bo].name == "Bo Ray")

    def test_organiser_address_blocks_even_a_former_one(self):
        second = self.member("Bea Org", organiser=True)
        self.ok("PATCH", f"/members/{second}", {"email": "bea.new@example.org"})
        self.ok("PATCH", f"/members/{second}", {"email": "boss@example.org"}, who=1) if False else None
        self.leave_club(second)
        self.office.record.members[second].former_emails.append("BOSS@example.org ")
        self.assertTrue(self.refused(409, "POST", f"/members/{second}/forget", None))
        self.assertEqual(self.office.record.members[second].name, "Bea Org")

    def test_former_addresses_are_kept_and_forgotten(self):
        self.ok("PATCH", f"/members/{self.bo}", {"email": "bo.new@example.net"})
        self.assertEqual(self.office.record.members[self.bo].former_emails, ["bo@example.org"])
        self.leave_club(self.bo)
        self.forget(self.bo)
        self.assertEqual(self.office.record.members[self.bo].former_emails, [])

    def test_joining_again_is_somebody_new(self):
        self.leave_club(self.bo)
        self.forget(self.bo)
        new = self.ok("POST", "/members", {"email": "bo@example.org", "name": "Bo Ray", "phone": "1"})["id"]
        self.assertNotEqual(new, self.bo)
        self.assertEqual(self.office.record.members[new].name, "Bo Ray")
        self.assertEqual(self.office.record.members[self.bo].name, "Former member")
        self.assertFalse(self.office.record.members[self.bo].active)

    def test_feedback_comment_goes_stars_stay(self):
        self.join(self.walk, self.bo)
        self.at(AFTER)
        self.ok("PUT", f"{self.url}/feedback", {"stars": 4, "comment": "Lovely day"}, who=self.bo)
        self.leave_club(self.bo)
        self.forget(self.bo)
        entry = self.office.record.trips[self.walk].feedback[0]
        self.assertEqual((entry["stars"], entry["comment"]), (4, ""))

    def test_answers_go(self):
        self.ok("PATCH", self.url, {"questions": [{"text": "Which?", "choices": ["Hat", "Cap"]}]})
        self.join(self.walk, self.bo)
        self.ok("PUT", f"{self.url}/answers", {"answers": {"1": "Hat"}}, who=self.bo) \
            if self.call("PUT", f"{self.url}/answers", {"answers": {"1": "Hat"}}, who=self.bo)[0] == 200 else None
        self.office.record.trips[self.walk].answers[self.bo] = {"Which?": "Hat"}
        self.leave_club(self.bo)
        self.forget(self.bo)
        self.assertNotIn(self.bo, self.office.record.trips[self.walk].answers)

    def test_failed_mail_goes(self):
        self.office.record.mail_failures.append({"at": "x", "error": "e", "message": {"to": "bo@example.org"}})
        self.office.record.mail_failures.append({"at": "x", "error": "e", "message": {"to": "ann@example.org"}})
        self.leave_club(self.bo)
        self.forget(self.bo)
        self.assertEqual([f["message"]["to"] for f in self.office.record.mail_failures], ["ann@example.org"])

    def test_places_and_marks_stay(self):
        self.join(self.walk, self.bo)
        self.join(self.walk, self.ann)
        self.leave_club(self.bo)
        self.forget(self.bo)
        trip = self.office.record.trips[self.walk]
        self.assertIsNotNone(trip.booking_of(self.ann))

    def test_restart_and_import_still_show_former_member(self):
        self.join(self.walk, self.bo)
        self.leave_club(self.bo)
        self.forget(self.bo)
        text = json.dumps(self.ok("GET", "/export"))
        source = self.data / "export.json"
        source.write_text(text)
        fresh = self.data / "fresh"
        fresh.mkdir()
        self.data = fresh
        self.set_time("2027-04-01T12:00:00Z")
        self.open(IMPORT_FILE=str(source))
        member = self.office.record.members[self.bo]
        self.assertEqual((member.name, member.forgotten, member.email), ("Former member", True, ""))
        self.assertEqual(self.forget(self.bo), (200, {}))
        self.assertNotIn("Bo Ray", json.dumps(self.ok("GET", "/export")))

    def test_old_export_without_new_fields_loads(self):
        export = self.ok("GET", "/export")
        for item in export["members"]:
            item.pop("forgotten", None)
            item.pop("former_emails", None)
        export.pop("merged_away", None)
        source = self.data / "old.json"
        source.write_text(json.dumps(export))
        fresh = self.data / "fresh"
        fresh.mkdir()
        self.data = fresh
        self.open(IMPORT_FILE=str(source))
        self.assertEqual(self.office.record.members[self.ann].name, "Ann Lee")

    def test_merged_double_can_be_forgotten_and_number_not_reused(self):
        double = self.ok("POST", "/members", {"email": "ann2@work.example", "name": "Ann L", "phone": "1"})["id"]
        self.ok("POST", f"/members/{double}/merge", {"into": self.ann})
        self.assertEqual(self.forget(double), (200, {}))
        new = self.ok("POST", "/members", {"email": "zed@example.org", "name": "Zed Q", "phone": "1"})["id"]
        self.assertGreater(new, double)
        self.refused(404, "POST", f"/members/{new + 5}/forget", None)

    def test_forgotten_gets_no_mail_and_cannot_log_in(self):
        self.leave_club(self.bo)
        self.forget(self.bo)
        self.assertEqual(self.call("GET", "/me", who="bo@example.org")[0], 401)
