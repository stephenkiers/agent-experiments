"""Change 11: correct a member's details."""

from support import BOSS, ClubTest


class CorrectMemberTest(ClubTest):
    def setUp(self):
        super().setUp()
        self.ann, self.bob = self.members("Ann Lee", "Bob Ray")

    def details(self, member):
        return {k: v for k, v in self.office.record.members[member].to_dict().items()
                if k in ("name", "phone", "email", "timezone")}

    def test_only_organisers_may(self):
        self.refused(403, "PATCH", f"/members/{self.ann}", {"phone": "1"}, who=self.ann)

    def test_each_field_changes_alone_or_together(self):
        self.ok("PATCH", f"/members/{self.ann}", {"phone": " 0722 "})
        self.assertEqual(self.details(self.ann)["phone"], "0722")
        self.ok("PATCH", f"/members/{self.ann}", {"name": "Ann Lee-Jones", "timezone": "Asia/Bishkek"})
        self.assertEqual(self.details(self.ann), {"name": "Ann Lee-Jones", "phone": "0722",
                                                  "email": "ann@example.org", "timezone": "Asia/Bishkek"})
        self.ok("PATCH", f"/members/{self.ann}", {"timezone": None, "phone": ""})
        self.assertEqual((self.details(self.ann)["timezone"], self.details(self.ann)["phone"]), (None, ""))
        self.ok("PATCH", f"/members/{self.ann}", {})

    def test_values_are_checked_as_when_adding_and_a_refusal_changes_nothing(self):
        for body in [{"name": ""}, {"name": 4}, {"name": None}, {"email": "nope"}, {"email": ""}, {"email": 5},
                     {"phone": 7}, {"timezone": "Mars/Base"}, {"timezone": 3}]:
            with self.subTest(body=body):
                self.refused(400, "PATCH", f"/members/{self.ann}", {"phone": "999", **body})
        self.assertEqual(self.details(self.ann)["phone"], "0700")

    def test_an_address_in_use_is_refused_whatever_its_case(self):
        self.refused(409, "PATCH", f"/members/{self.ann}", {"email": " BOB@example.org ", "phone": "1"})
        self.assertEqual(self.details(self.ann)["phone"], "0700")

    def test_a_member_may_keep_their_own_address_written_differently(self):
        self.ok("PATCH", f"/members/{self.ann}", {"email": "  Ann@Example.org "})
        self.assertEqual(self.details(self.ann)["email"], "Ann@Example.org")

    def test_missing_or_removed_members(self):
        self.refused(404, "PATCH", "/members/99", {"phone": "1"})
        self.ok("DELETE", f"/members/{self.bob}")
        self.refused(404, "PATCH", f"/members/{self.bob}", {"phone": "1"})

    def test_an_address_of_a_removed_member_may_be_used_again(self):
        self.ok("DELETE", f"/members/{self.bob}")
        self.ok("PATCH", f"/members/{self.ann}", {"email": "bob@example.org"})

    def test_bookings_stay_and_the_new_address_is_the_one_used_for_mail(self):
        walk = self.trip()
        self.join(walk, self.ann)
        self.ok("PATCH", f"/members/{self.ann}", {"email": "ann.new@example.org"})
        self._emails[self.ann] = "ann.new@example.org"
        self.assertEqual(self.standing(walk, self.ann), {"status": "going"})
        self.ok("POST", f"/trips/{walk}/cancel")
        self.assertEqual([m["to"] for m in self.mails("cancelled")], ["ann.new@example.org"])
        self.refused(401, "GET", "/trips", who="ann@example.org")

    def test_bunkmate_requests_follow_the_new_address(self):
        walk = self.trip()
        self.join(walk, self.ann)
        self.join(walk, self.bob)
        self.ok("POST", f"/trips/{walk}/bunkmates", {"with": ["bob@example.org"]}, who=self.ann)
        self.ok("PATCH", f"/members/{self.bob}", {"email": "bob.new@example.org"})
        self.assertEqual(self.office.record.trips[walk].hut.requests[self.ann], ["bob.new@example.org"])


class CorrectAddressLoginTest(ClubTest):
    environ = {}

    def test_login_links_go_to_the_new_address_only(self):
        ann = self.ok("POST", "/members", {"email": "ann@example.org", "name": "Ann Lee"}, who=None,
                      headers=self.boss_session())["id"]
        self.ok("POST", "/login/request", {"email": "ann@example.org"}, who=None)
        old_token = self.mails("login")[-1]["body"].split("token=")[1].split()[0]
        self.ok("PATCH", f"/members/{ann}", {"email": "ann.new@example.org"}, who=None, headers=self.boss_session())
        self.refused(401, "POST", "/login", {"token": old_token}, who=None)       # the old link is dead
        self.ok("POST", "/login/request", {"email": "ann@example.org"}, who=None)
        self.assertEqual(len(self.mails("login")), 2)       # (the boss's own link, Ann's first) nothing new to the old address
        self.ok("POST", "/login/request", {"email": " Ann.New@example.org"}, who=None)
        self.assertEqual(len(self.mails("login")), 3)
        mail = self.mails("login")[-1]
        self.assertEqual(mail["to"], "ann.new@example.org")
        token = mail["body"].split("token=")[1].split()[0]
        self.assertEqual(self.ok("POST", "/login", {"token": token}, who=None)["member_id"], ann)

    def boss_session(self):
        if not hasattr(self, "_boss"):
            self.ok("POST", "/login/request", {"email": BOSS}, who=None)
            token = self.mails("login")[-1]["body"].split("token=")[1].split()[0]
            self._boss = {"Authorization": "Bearer " + self.ok("POST", "/login", {"token": token}, who=None)["session"]}
        return self._boss
