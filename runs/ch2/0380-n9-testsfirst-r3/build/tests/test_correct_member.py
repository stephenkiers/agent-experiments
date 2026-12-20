"""Correcting a member's details with PATCH /members/{id}."""
from unittest import mock

from tests.support import ClubTest


class CorrectMember(ClubTest):
    def setUp(self):
        super().setUp()
        self.mary = self.member("Mary Oakes")
        self.path = f"/members/{self.mary['member_id']}"

    def patch(self, body, expect=200, who=None, path=None):
        return self.call("PATCH", path or self.path, body, who or self.boss, expect)

    def record(self):
        members = self.call("GET", "/members", who=self.boss)["members"]
        return next(m for m in members if m["id"] == self.mary["member_id"])

    def ask_for_link(self, email):
        before = len(self.mail("login"))
        self.call("POST", "/login/request", {"email": email})
        return self.mail("login")[before:]

    def token(self, message):
        return message["body"].split("token=")[1].split()[0]

    def test_each_value_can_be_corrected_on_its_own(self):
        self.patch({"name": "  Mary   Smith "})
        self.patch({"phone": "07700 900111"})
        record = self.record()
        self.assertEqual((record["name"], record["phone"], record["email"]),
                         ("Mary Smith", "07700 900111", "mary@example.org"))
        self.patch({"phone": ""})
        self.assertEqual(self.record()["phone"], "")

    def test_values_are_checked_as_when_adding_and_nothing_is_half_saved(self):
        before = self.record()
        for bad in ({"name": " "}, {"name": None}, {"name": "x" * 101}, {"phone": 7},
                    {"phone": "1" * 51}, {"email": "nonsense"}, {"email": None}):
            self.patch({"name": "Changed", **bad}, 400)
        self.assertEqual(self.record(), before)

    def test_only_organisers(self):
        self.patch({"name": "Me"}, 403, who=self.mary)

    def test_another_members_address_is_refused(self):
        self.member("Ann Bell")
        reply = self.patch({"email": " ANN @example.org"}, 409)
        self.assertEqual(reply["error"], "email_taken")
        self.assertTrue(reply["message"])
        self.assertEqual(self.record()["email"], "mary@example.org")

    def test_own_address_written_differently_is_allowed_and_links_keep_working(self):
        link = self.token(self.ask_for_link("mary@example.org")[0])
        self.patch({"email": " Mary @Example.org"})
        self.assertEqual(self.record()["email"], "Mary@Example.org")
        self.call("POST", "/login", {"token": link})

    def test_missing_or_removed_member_is_404(self):
        self.patch({"name": "x"}, 404, path="/members/999")
        self.call("DELETE", self.path, who=self.boss)
        for body in ({"name": "x"}, {"email": "new@example.org"}, {"email": "bad"}, {}):
            self.patch(body, 404)
        self.assertEqual(self.record()["name"], "Mary Oakes")

    def test_login_moves_to_the_new_address(self):
        old_link = self.token(self.ask_for_link("mary@example.org")[0])
        self.patch({"email": "new@example.org"})
        self.call("POST", "/login", {"token": old_link}, expect=401)
        self.assertEqual(self.ask_for_link("mary@example.org"), [])
        [message] = self.ask_for_link("new@example.org")
        self.assertEqual(message["to"], "new@example.org")
        reply = self.call("POST", "/login", {"token": self.token(message)})
        self.assertEqual(reply["member_id"], self.mary["member_id"])

    def test_bookings_stay(self):
        ann = self.member("Ann Bell")
        trip = self.trip(places=1)
        self.signup(trip, self.mary, guest_name=None)
        self.signup(trip, ann)
        self.patch({"email": "new@example.org", "name": "Mary Smith"})
        view = self.view(trip)
        self.assertEqual([p["member_id"] for p in view["going"]], [self.mary["member_id"]])
        self.assertEqual([p["member_id"] for p in view["waiting"]], [ann["member_id"]])

    def test_unsent_mail_follows_the_new_address(self):
        trip = self.trip()
        with mock.patch.object(self.app.mailer, "send", side_effect=OSError("down")):
            self.call("POST", "/login/request", {"email": "mary@example.org"})
            self.signup(trip, self.mary)
        self.patch({"email": "new@example.org"})
        before = len(self.mail())
        self.at("2027-04-01T08:10:00Z")
        sent = self.mail()[before:]
        self.assertEqual([(m["kind"], m["to"]) for m in sent],
                         [("signed_up", "new@example.org")])
