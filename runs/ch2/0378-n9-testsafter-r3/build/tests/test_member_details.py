"""Organisers correcting a member's name, phone number or email address."""
import unittest

from support import ClubTest


class MemberDetailsTest(ClubTest):
    def setUp(self):
        super().setUp()
        self.ann = self.member("Ann")

    def patch(self, member_id, data, session=None):
        return self.call("PATCH", f"/members/{member_id}", session or self.boss, data)

    def record(self, member_id):
        listed = self.ok("GET", "/members", self.boss)["members"]
        return next(m for m in listed if m["id"] == member_id)

    def token(self, address):
        self.ok("POST", "/login/request", data={"email": address})
        return self.mail("login", address)[-1]["body"].split("token=")[1].split()[0]

    def test_correct_name_and_phone_leaving_the_rest(self):
        self.assertEqual(self.patch(self.ann[0], {"name": "  Anne   Jones ", "phone": "0711"})[0],
                         200)
        record = self.record(self.ann[0])
        self.assertEqual((record["name"], record["phone"], record["email"]),
                         ("Anne Jones", "0711", "ann@example.org"))

    def test_values_are_checked_as_when_adding(self):
        before = self.record(self.ann[0])
        for data in ({"name": " "}, {"name": None}, {"phone": 7}, {"phone": "1" * 51},
                     {"email": "nobody"}, {"name": "Changed", "email": ""}):
            with self.subTest(data=data):
                self.assertEqual(self.patch(self.ann[0], data)[0], 400)
        self.assertEqual(self.record(self.ann[0]), before)

    def test_only_organisers(self):
        self.assertEqual(self.patch(self.ann[0], {"name": "Me"}, self.ann[1])[0], 403)

    def test_another_members_address_is_refused_with_a_message(self):
        self.member("Bob")
        request_data = {"email": " B OB@Example.org "}
        self.assertEqual(self.patch(self.ann[0], request_data),
                         (409, {"error": "email_taken"}))
        self.assertEqual(self.record(self.ann[0])["email"], "ann@example.org")

    def test_own_address_written_differently_keeps_links_working(self):
        token = self.token("ann@example.org")
        self.assertEqual(self.patch(self.ann[0], {"email": "Ann@Example.org"})[0], 200)
        self.assertEqual(self.record(self.ann[0])["email"], "Ann@Example.org")
        self.ok("POST", "/login", data={"token": token})

    def test_new_address_replaces_the_old_for_logging_in_and_bookings_stay(self):
        trip = self.trip()
        self.signup(trip, self.ann)
        old_token = self.token("ann@example.org")
        self.assertEqual(self.patch(self.ann[0], {"email": "anne@example.org"})[0], 200)

        self.assertEqual(self.call("POST", "/login", data={"token": old_token})[0], 401)
        sent = len(self.mail("login"))
        self.ok("POST", "/login/request", data={"email": "ann@example.org"})
        self.assertEqual(len(self.mail("login")), sent)
        session = self.login("anne@example.org")
        self.assertEqual([m["member_id"] for m in self.show(trip, self.boss)["going"]],
                         [self.ann[0]])
        self.assertEqual(self.show(trip, session)["places_taken"], 1)

    def test_missing_and_removed_members_are_not_found(self):
        self.ok("DELETE", f"/members/{self.ann[0]}", self.boss)
        for member_id in (self.ann[0], 999):
            for data in ({"name": "New"}, {"organiser": True}, {}):
                with self.subTest(member_id=member_id, data=data):
                    self.assertEqual(self.patch(member_id, data)[0], 404)
        self.assertEqual(self.record(self.ann[0])["name"], "Ann Smith")

    def test_removed_members_address_stays_with_their_record(self):
        bob = self.member("Bob")
        self.ok("DELETE", f"/members/{self.ann[0]}", self.boss)
        self.assertEqual(self.patch(bob[0], {"email": "ann@example.org"})[0], 409)


if __name__ == "__main__":
    unittest.main()
