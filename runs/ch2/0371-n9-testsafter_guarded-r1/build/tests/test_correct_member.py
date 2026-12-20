import unittest
from unittest import mock

from helpers import BOSS, ClubTest


class CorrectMember(ClubTest):
    def patch(self, who, expect=None, **body):
        return self.call("PATCH", f"/members/{who[0]}", self.boss, body, expect=expect)

    def link_token(self, address):
        self.call("POST", "/login/request", body={"email": address})
        return self.outbox("login", address)[-1]["body"].split("token=")[1].split()[0]

    def test_details_are_changed(self):
        a = self.member("Ann A")
        reply = self.patch(a, name="Ann  Brown", phone=" 0123 ")
        self.assertEqual((reply["name"], reply["phone"], reply["email"]),
                         ("Ann Brown", "0123", a[1]))

    def test_organisers_only(self):
        a = self.member("Ann A")
        self.call("PATCH", f"/members/{a[0]}", a[2], {"name": "X"}, expect=403)

    def test_bad_values_are_refused_and_nothing_changes(self):
        a = self.member("Ann A")
        for body in ({"name": " "}, {"name": "x" * 201}, {"phone": 7}, {"email": "nope"}):
            reply = self.patch(a, expect=400, **{"phone": "999", **body})
            self.assertIn("message", reply)
        self.assertEqual(self.call("GET", "/members", self.boss)["members"][-1]["phone"], "07700")

    def test_address_of_another_member_is_refused(self):
        a, b = self.member("Ann A"), self.member("Bob B")
        reply = self.patch(a, expect=409, email=" BOB @Example.org")
        self.assertIn("message", reply)

    def test_own_address_written_differently_keeps_links(self):
        a = self.member("Ann A")
        token = self.link_token(a[1])
        self.assertEqual(self.patch(a, email="ANN@example.org")["email"], "ANN@example.org")
        self.call("POST", "/login", body={"token": token})

    def test_missing_removed_and_erased_members_are_not_found(self):
        a, b = self.member("Ann A"), self.member("Bob B")
        self.call("DELETE", f"/members/{a[0]}", self.boss)
        self.call("POST", f"/members/{b[0]}/erase", self.boss)
        for member_id in (a[0], b[0], 999):
            self.patch((member_id,), expect=404, name="X")

    def test_new_address_takes_over_and_bookings_stay(self):
        a = self.member("Ann A")
        trip = self.trip()
        self.signup(trip, a)
        token = self.link_token(a[1])
        self.patch(a, email="new@example.org")
        self.call("POST", "/login", body={"token": token}, expect=401)
        before = len(self.outbox("login"))
        self.call("POST", "/login/request", body={"email": a[1]})
        self.assertEqual(len(self.outbox("login")), before)
        self.login("new@example.org")
        self.assertEqual(self.me(trip, a)["status"], "going")

    def test_unsent_mail_follows_the_new_address(self):
        a = self.member("Ann A")
        trip = self.trip()
        with mock.patch.object(self.app.mailer.outbox, "write", side_effect=OSError("down")):
            self.call("POST", "/login/request", body={"email": a[1]})
            self.signup(trip, a)
            self.patch(a, email="new@example.org")
        logins = len(self.outbox("login"))
        self.forward(minutes=10)
        self.assertEqual([m["to"] for m in self.outbox("signed_up")], ["new@example.org"])
        self.assertEqual(len(self.outbox("login")), logins)


if __name__ == "__main__":
    unittest.main()
