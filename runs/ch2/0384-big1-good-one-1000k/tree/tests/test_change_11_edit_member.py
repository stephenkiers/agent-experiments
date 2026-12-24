"""Change 11: correct a member's details."""

from support import ClubTest


class EditMemberTest(ClubTest):
    def setUp(self):
        super().setUp()
        self.ann, self.bob = self.members("Ann Lee", "Bob Ray")

    def details(self, member):
        return self.ok("GET", "/me", who=member)

    def test_only_organisers_may(self):
        self.refused(403, "PATCH", f"/members/{self.bob}", {"phone": "1"}, who=self.ann)

    def test_changes_each_value(self):
        self.ok("PATCH", f"/members/{self.ann}", {"name": " Ann Smith ", "phone": "0711",
                                                  "timezone": "Asia/Bishkek"})
        self.assertEqual(self.details(self.ann), {"id": self.ann, "name": "Ann Smith", "email": "ann@example.org",
                                                  "phone": "0711", "organiser": False, "timezone": "Asia/Bishkek"})
        self.ok("PATCH", f"/members/{self.ann}", {"timezone": None, "phone": ""})
        self.assertEqual((self.details(self.ann)["timezone"], self.details(self.ann)["phone"]), (None, ""))
        self.ok("PATCH", f"/members/{self.ann}", {})
        self.assertEqual(self.details(self.ann)["name"], "Ann Smith")

    def test_values_are_checked_as_when_adding(self):
        for body in [{"email": "nope"}, {"email": ""}, {"name": ""}, {"name": "  "}, {"name": 5}, {"phone": 5},
                     {"timezone": "Mars/Base"}, {"email": 5}]:
            with self.subTest(body=body):
                self.assertTrue(self.refused(400, "PATCH", f"/members/{self.ann}", {"phone": "9", **body}))
        self.assertEqual(self.details(self.ann)["phone"], "0700")

    def test_an_address_in_use_is_refused_ignoring_case_and_spaces(self):
        self.assertTrue(self.refused(409, "PATCH", f"/members/{self.ann}", {"email": " BOB@example.org "}))
        self.assertEqual(self.details(self.ann)["email"], "ann@example.org")

    def test_a_member_may_keep_their_own_address_written_differently(self):
        self.ok("PATCH", f"/members/{self.ann}", {"email": " Ann@Example.org "})
        self._emails[self.ann] = "ann@example.org"
        self.assertEqual(self.details(self.ann)["email"], "Ann@Example.org")

    def test_unknown_or_removed_members_are_not_found(self):
        self.refused(404, "PATCH", "/members/99", {"phone": "1"})
        self.ok("DELETE", f"/members/{self.bob}")
        self.refused(404, "PATCH", f"/members/{self.bob}", {"phone": "1"})

    def test_bookings_stay_and_the_old_address_is_dropped(self):
        walk = self.trip()
        self.join(walk, self.ann)
        self.ok("PATCH", f"/members/{self.ann}", {"email": "ann.new@example.org"})
        self._emails[self.ann] = "ann.new@example.org"
        self.assertEqual(self.standing(walk, self.ann), {"status": "going"})
        self.refused(401, "GET", "/trips", who="ann@example.org")
        self.assertEqual(self.ok("GET", "/trips", who="ann.new@example.org")["trips"][0]["me"], {"status": "going"})
        self.member("Old Owner")  # the old address is free for someone else
        self.ok("POST", "/members", {"email": "ann@example.org", "name": "Another"})


class EditMemberLoginTest(ClubTest):
    environ = {}

    def test_links_go_to_the_new_address_and_old_ones_stop(self):
        session = self.ok("POST", "/login/request", {"email": "boss@example.org"}, who=None)
        token = self.mails("login")[-1]["body"].split("token=")[1].split()[0]
        # log in as the boss through a session, to add a member
        boss = self.ok("POST", "/login", {"token": token}, who=None)["session"]
        headers = {"Authorization": f"Bearer {boss}"}
        ann = self.ok("POST", "/members", {"email": "ann@example.org", "name": "Ann Lee"}, who=None,
                      headers=headers)["id"]
        self.ok("POST", "/login/request", {"email": "ann@example.org"}, who=None)
        old_token = self.mails("login")[-1]["body"].split("token=")[1].split()[0]
        self.ok("PATCH", f"/members/{ann}", {"email": "ann.new@example.org"}, who=None, headers=headers)
        self.refused(401, "POST", "/login", {"token": old_token}, who=None)
        self.ok("POST", "/login/request", {"email": "ann@example.org"}, who=None)
        self.assertEqual([m["to"] for m in self.mails("login")].count("ann@example.org"), 1)  # none new
        self.ok("POST", "/login/request", {"email": "ann.new@example.org"}, who=None)
        self.assertEqual(self.mails("login")[-1]["to"], "ann.new@example.org")
        new_token = self.mails("login")[-1]["body"].split("token=")[1].split()[0]
        self.assertEqual(self.ok("POST", "/login", {"token": new_token}, who=None)["member_id"], ann)
