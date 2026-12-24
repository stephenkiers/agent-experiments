"""Change 6: who is cooking, volunteering, and what a plain member may see of others."""

import json

from support import ClubTest


def food(item, per_person, unit="g"):
    return {"item": item, "per_person": per_person, "unit": unit, "allergens": []}


class VolunteerTest(ClubTest):
    def setUp(self):
        super().setUp()
        self.ann, self.bob, self.cat = self.members("Ann Lee", "Bob Ray", "Cat Fox")
        self.walk = self.trip()
        self.join(self.walk, self.ann)
        self.join(self.walk, self.bob)
        self.url = f"/trips/{self.walk}"
        self.meal = self.ok("POST", f"{self.url}/meals", {"name": "Stew", "kind": "dinner",
                                                          "ingredients": [food("beef", 100)]})["id"]
        self.job = f"{self.url}/meals/{self.meal}/volunteer"

    def view(self, who=1):
        return self.ok("GET", f"{self.url}/meals", who=who)["meals"][0]

    def test_nobody_has_the_jobs_to_start_with(self):
        view = self.view()
        self.assertEqual((view["cook"], view["cook_name"], view["shopper"], view["shopper_name"]),
                         (None, None, None, None))

    def test_take_hold_and_give_up(self):
        self.ok("POST", self.job, {"role": "cook"}, who=self.ann)
        self.ok("POST", self.job, {"role": "cook"}, who=self.ann)         # again: nothing changes
        self.ok("POST", self.job, {"role": "shopper"}, who=self.bob)
        view = self.view()
        self.assertEqual((view["cook"], view["shopper"]), (self.ann, self.bob))
        self.ok("POST", self.job, {"role": "cook", "volunteer": False}, who=self.bob)   # not theirs: nothing
        self.assertEqual(self.view()["cook"], self.ann)
        self.ok("POST", self.job, {"role": "cook", "volunteer": False}, who=self.ann)
        self.ok("POST", self.job, {"role": "cook", "volunteer": False}, who=self.ann)
        self.assertIsNone(self.view()["cook"])
        self.assertEqual(self.view()["shopper"], self.bob)

    def test_names_are_full_for_organisers_and_short_for_members(self):
        self.ok("POST", self.job, {"role": "cook"}, who=self.ann)
        self.assertEqual(self.view(1)["cook_name"], "Ann Lee")
        self.assertEqual(self.view(self.bob)["cook_name"], "Ann L.")

    def test_refusals(self):
        self.refused(400, "POST", self.job, {"role": "chef"}, who=self.ann)
        self.refused(400, "POST", self.job, {}, who=self.ann)
        self.refused(400, "POST", self.job, {"role": "cook", "volunteer": "yes"}, who=self.ann)
        self.ok("POST", self.job, {"role": "cook"}, who=self.ann)
        self.refused(409, "POST", self.job, {"role": "cook"}, who=self.bob)
        self.refused(409, "POST", self.job, {"role": "shopper"}, who=self.cat)           # not going
        self.refused(404, "POST", f"{self.url}/meals/99/volunteer", {"role": "cook"}, who=self.ann)
        self.refused(404, "POST", f"/trips/99/meals/{self.meal}/volunteer", {"role": "cook"}, who=self.ann)
        self.assertEqual(self.view()["cook"], self.ann)

    def test_cancelled_and_started_trips(self):
        self.ok("POST", f"{self.url}/cancel")
        self.refused(409, "POST", self.job, {"role": "cook"}, who=self.ann)
        other = self.trip()
        self.join(other, self.ann)
        meal = self.ok("POST", f"/trips/{other}/meals", {"name": "Tea", "kind": "snack"})["id"]
        self.set_time("2027-05-01T09:00:00Z")
        self.refused(409, "POST", f"/trips/{other}/meals/{meal}/volunteer", {"role": "cook"}, who=self.ann)

    def test_organisers_still_name_a_cook(self):
        self.ok("PATCH", f"{self.url}/meals/{self.meal}", {"cook": self.bob, "shopper": self.ann})
        self.assertEqual(self.view()["cook_name"], "Bob Ray")
        self.ok("PATCH", f"{self.url}/meals/{self.meal}", {"cook": None})
        self.assertIsNone(self.view()["cook_name"])

    def test_it_works_after_the_plan_is_locked(self):
        self.set_time("2027-04-30T08:00:00Z")
        self.ok("POST", self.job, {"role": "cook"}, who=self.ann)


class PrivacyTest(ClubTest):
    def setUp(self):
        super().setUp()
        self.ann = self.member("Ann Lee", phone="0711111")
        self.mary = self.ok("POST", "/members", {"email": "mary.o@example.org", "name": "Mary O'Brien",
                                                 "phone": "0799999"})["id"]
        self._emails[self.mary] = "mary.o@example.org"
        self.zed = self.member("Zed Poe", organiser=True, phone="0755555")
        self.walk = self.trip()
        self.ok("PATCH", f"/trips/{self.walk}", {"contacts": [self.zed]})
        self.url = f"/trips/{self.walk}"
        self.join(self.walk, self.ann)
        self.join(self.walk, self.mary)
        self.ok("PUT", f"{self.url}/rooms", {"rooms": [{"name": "Oak", "beds": 4}]})
        meal = self.ok("POST", f"{self.url}/meals", {"name": "Stew", "kind": "dinner"})["id"]
        self.ok("POST", f"{self.url}/meals/{meal}/volunteer", {"role": "cook"}, who=self.mary)
        self.ok("POST", f"{self.url}/costs", {"description": "Hut", "amount": "40", "paid_by": self.mary})

    def test_a_member_sees_no_contact_details_and_only_short_names(self):
        seen = []
        for path in (f"/trips/{self.walk}", "/trips", f"{self.url}/cabins", f"{self.url}/meals",
                     f"{self.url}/costs", f"{self.url}/settlement", f"{self.url}/pack"):
            status, reply = self.call("GET", path, who=self.ann)
            if status == 200:
                seen.append(json.dumps(reply))
        text = " ".join(seen)
        for secret in ("mary.o@example.org", "0799999", "O'Brien", "zed@example.org", "0755555"):
            self.assertNotIn(secret, text)
        self.assertIn("Mary O.", text)

    def test_organisers_see_full_names(self):
        text = json.dumps([self.ok("GET", f"{self.url}/meals"), self.ok("GET", f"{self.url}/settlement"),
                           self.ok("GET", f"{self.url}/cabins")])
        self.assertIn("Mary O'Brien", text)

    def test_mail_signs_for_organisers_in_short_form_to_members_only(self):
        self.ok("POST", f"{self.url}/cancel")
        to_member = [m for m in self.mails("cancelled") if m["to"] == "ann@example.org"][0]
        self.assertIn("Zed P.", to_member["body"])
        self.assertNotIn("Zed Poe", to_member["body"])

    def test_the_payee_is_named_in_full_in_a_pay_mail(self):
        self.set_time("2027-05-02T08:00:00Z")
        self.ok("POST", f"{self.url}/settle")
        mail = self.mails("owe")[0]
        self.assertEqual(mail["to"], "ann@example.org")
        self.assertIn("Mary O'Brien", mail["body"])

    def test_no_mail_to_a_member_holds_anothers_address_or_phone(self):
        self.ok("PUT", f"{self.url}/rooms", {"rooms": [{"name": "Oak", "beds": 4}]})
        self.set_time("2027-05-02T08:00:00Z")
        self.ok("POST", f"{self.url}/settle")
        for mail in self.mails():
            if mail["to"] == "ann@example.org":
                for secret in ("mary.o@example.org", "0799999", "0755555"):
                    self.assertNotIn(secret, mail["body"] + mail["subject"])
