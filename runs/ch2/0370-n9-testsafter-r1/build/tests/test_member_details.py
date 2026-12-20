"""Organisers correcting a member's name, phone number or email address."""
import unittest

from support import ServerTest


class MemberDetailsTest(ServerTest):
    def setUp(self):
        super().setUp()
        self.ann = self.member("Ann Smith")

    def patch(self, member_id, body, session=None):
        return self.call("PATCH", f"/members/{member_id}", session or self.chief, body)

    def listed(self, member_id):
        everyone = self.ok("GET", "/members", self.chief)["members"]
        return next(m for m in everyone if m["id"] == member_id)

    def test_details_are_changed_one_at_a_time_or_together(self):
        self.assertEqual(self.patch(self.ann[0], {"phone": "07700 111111"})[0], 200)
        self.assertEqual(self.listed(self.ann[0])["name"], "Ann Smith")
        status, reply = self.patch(self.ann[0], {"name": "Ann Jones", "phone": ""})
        self.assertEqual((status, reply["name"], reply["phone"]), (200, "Ann Jones", ""))
        self.assertEqual(reply["email"], self.ann[2])

    def test_bad_values_are_refused_and_nothing_changes(self):
        before = self.listed(self.ann[0])
        for bad in ({"name": " "}, {"name": None}, {"phone": "1" * 51},
                    {"email": "not an address"}):
            status, reply = self.patch(self.ann[0], {"name": "New Name", **bad})
            self.assertEqual(status, 400, bad)
            self.assertTrue(reply["message"])
        self.assertEqual(self.listed(self.ann[0]), before)

    def test_another_members_address_is_refused(self):
        bob = self.member("Bob Brown")
        status, reply = self.patch(self.ann[0], {"email": " BOB@Example.org "})
        self.assertEqual(status, 409)
        self.assertTrue(reply["message"])
        self.assertEqual(self.listed(self.ann[0])["email"], self.ann[2])
        self.assertEqual(self.listed(bob[0])["email"], bob[2])

    def test_own_address_written_differently_is_allowed(self):
        token = self.token(self.ann[2])
        self.assertEqual(self.patch(self.ann[0], {"email": "Ann@Example.org"})[0], 200)
        self.assertEqual(self.listed(self.ann[0])["email"], "Ann@Example.org")
        self.ok("POST", "/login", body={"token": token})

    def test_login_moves_to_the_new_address_and_bookings_stay(self):
        trip = self.trip()
        self.signup(trip, self.ann)
        old_token = self.token(self.ann[2])
        sent_to_old = len(self.mail("login", self.ann[2]))
        self.assertEqual(self.patch(self.ann[0], {"email": "new@example.org"})[0], 200)
        self.assertEqual(self.call("POST", "/login", body={"token": old_token})[0], 401)
        self.ok("POST", "/login/request", body={"email": self.ann[2]})
        self.assertEqual(len(self.mail("login", self.ann[2])), sent_to_old)
        session = self.login("new@example.org")
        self.assertEqual(self.view(trip, (self.ann[0], session))["me"]["status"], "going")

    def test_missing_and_removed_members_are_not_found(self):
        self.assertEqual(self.patch(9999, {"name": "Nobody"})[0], 404)
        self.ok("DELETE", f"/members/{self.ann[0]}", self.chief)
        for body in ({"name": "Ann Jones"}, {"organiser": True}):
            self.assertEqual(self.patch(self.ann[0], body)[0], 404, body)
        self.ok("POST", f"/members/{self.ann[0]}/erase", self.chief)
        self.assertEqual(self.patch(self.ann[0], {"name": "Ann Jones"})[0], 404)

    def test_only_organisers_may_change_details(self):
        status, _ = self.patch(self.ann[0], {"name": "Me"}, session=self.ann[1])
        self.assertEqual(status, 403)


if __name__ == "__main__":
    unittest.main()
