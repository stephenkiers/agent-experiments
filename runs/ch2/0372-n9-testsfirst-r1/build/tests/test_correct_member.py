"""Change 4: correct a member's details."""
import os

from tests.support import ClubTest, TRIP, REMINDER_DUE


class CorrectAMember(ClubTest):
    def setUp(self):
        super().setUp()
        self.ann = self.member("Ann")
        self.path = f"/members/{self.ann.id}"

    def patch(self, body):
        return self.ok("PATCH", self.path, body, self.org)

    def listed(self):
        everyone = self.ok("GET", "/members", session=self.org)["members"]
        return next(m for m in everyone if m["id"] == self.ann.id)

    def test_only_the_values_given_change(self):
        self.patch({"phone": " 0799 "})
        self.patch({"name": "  Anne   Jones "})
        got = self.listed()
        self.assertEqual((got["name"], got["phone"], got["email"]),
                         ("Anne Jones", "0799", self.ann.email))

    def test_values_are_checked_as_when_adding_and_nothing_is_half_saved(self):
        before = self.listed()
        for bad in ({"name": " "}, {"name": 5}, {"phone": None}, {"email": "ann"},
                    {"email": ""}, {"name": "New", "email": "a@b@c"}):
            self.refused(400, "PATCH", self.path, bad, self.org)
        self.assertEqual(self.listed(), before)

    def test_another_members_address_is_refused(self):
        self.member("Bob")
        self.refused(409, "PATCH", self.path, {"email": " BOB@Club.Example "}, self.org)
        self.assertEqual(self.listed()["email"], self.ann.email)

    def test_own_address_written_differently_keeps_links(self):
        self.clear_mail()
        self.ok("POST", "/login/request", {"email": self.ann.email})
        token = self.mail(kind="login")[0]["body"].split("token=")[1].split()[0]
        self.assertEqual(self.patch({"email": " Ann@Club.Example "})["email"], "Ann@Club.Example")
        self.ok("POST", "/login", {"token": token})

    def test_only_organisers(self):
        self.refused(403, "PATCH", self.path, {"phone": "1"}, self.ann.session)

    def test_unknown_removed_or_erased_member_is_not_found(self):
        self.refused(404, "PATCH", "/members/999", {"phone": "1"}, self.org)
        self.ok("DELETE", self.path, session=self.org)
        for body in ({"phone": "1"}, {"organiser": True}, {"email": "bad"}, {}):
            self.refused(404, "PATCH", self.path, body, self.org)
        self.ok("POST", self.path + "/erase", {}, self.org)
        self.refused(404, "PATCH", self.path, {"name": "Ann"}, self.org)

    def test_new_address_takes_over_login_and_bookings_stay(self):
        trip = self.trip()
        self.signup(trip, self.ann)
        self.clear_mail()
        self.ok("POST", "/login/request", {"email": self.ann.email})
        old_token = self.mail(kind="login")[0]["body"].split("token=")[1].split()[0]
        self.patch({"email": "anne@new.example"})

        self.refused(401, "POST", "/login", {"token": old_token})
        self.clear_mail()
        self.ok("POST", "/login/request", {"email": self.ann.email})
        self.assertEqual(self.mail(), [])
        self.login("anne@new.example")
        self.assertEqual(self.me(trip, self.ann)["status"], "going")
        self.at(REMINDER_DUE)
        self.assertEqual([m["to"] for m in self.mail(kind="reminder")], ["anne@new.example"])

    def test_unsent_mail_follows_the_new_address(self):
        """A mail service that is down must not later send to the old address."""
        self.ok("POST", "/trips", {"title": "Walk", "starts_at": TRIP, "places": 1}, self.org,
                status=201)
        self.clear_mail()
        box = os.path.join(self.data, "outbox")
        open(box, "w").close()                      # sending now fails
        self.ok("POST", "/trips/1/signup", {}, self.ann.session)
        self.ok("POST", "/login/request", {"email": self.ann.email})
        self.patch({"email": "anne@new.example"})
        os.remove(box)
        self.at("2027-04-01T13:00:00Z")             # time to try again
        self.assertEqual([(m["to"], m["kind"]) for m in self.mail()],
                         [("anne@new.example", "signed_up")])
