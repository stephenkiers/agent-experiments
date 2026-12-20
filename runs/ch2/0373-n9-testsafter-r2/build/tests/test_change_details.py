import sys
import types
import unittest

from support import ServerTest

NEW = "ann.new@example.org"


class ChangeDetails(ServerTest):
    def setUp(self):
        super().setUp()
        self.ann_id, self.ann = self.member("Ann A")
        self.path = f"/members/{self.ann_id}"

    def patch(self, **body):
        return self.call("PATCH", self.path, body, self.boss)

    def details(self):
        return self.ok("GET", "/me", session=self.ann)

    def link_token(self, email):
        self.ok("POST", "/login/request", {"email": email})
        return self.mail("login", email)[-1]["body"].split("/login?token=")[1].split()[0]

    def test_organiser_corrects_details(self):
        self.assertEqual(self.patch(name="Ann Archer", phone="0999")[0], 200)
        me = self.details()
        self.assertEqual((me["name"], me["phone"], me["email"]),
                         ("Ann Archer", "0999", "ann@example.org"))

    def test_bad_values_change_nothing(self):
        before = self.details()
        for bad in ({"name": " "}, {"phone": 7}, {"email": "nonsense"}, {"email": None}):
            self.refused("bad_request", "PATCH", self.path, {"name": "New", **bad}, self.boss)
        self.assertEqual(self.details(), before)

    def test_another_members_address_is_refused(self):
        self.member("Bob B", login=False)
        before = self.details()
        status, reply = self.patch(name="New", email=" BOB @Example.org")
        self.assertEqual((status, reply["error"]), (409, "duplicate_email"))
        self.assertTrue(reply["message"])
        self.assertEqual(self.details(), before)

    def test_own_address_written_differently_keeps_links(self):
        token = self.link_token("ann@example.org")
        self.assertEqual(self.patch(email="Ann@Example.org")[0], 200)
        self.assertEqual(self.details()["email"], "Ann@Example.org")
        self.ok("POST", "/login", {"token": token})

    def test_missing_or_removed_member(self):
        self.refused("not_found", "PATCH", "/members/999", {"name": "X"}, self.boss)
        self.ok("DELETE", self.path, session=self.boss)
        status, reply = self.patch(name="X")
        self.assertEqual((status, reply["error"]), (404, "not_found"))

    def test_new_address_takes_over_and_bookings_stay(self):
        trip = self.trip()
        self.signup(trip, self.ann)
        token = self.link_token("ann@example.org")
        self.assertEqual(self.patch(email=NEW)[0], 200)
        self.refused("not_logged_in", "POST", "/login", {"token": token})
        before = len(self.mail(to="ann@example.org"))
        self.ok("POST", "/login/request", {"email": "ann@example.org"})
        self.assertEqual(len(self.mail(to="ann@example.org")), before)
        self.assertEqual(self.login(NEW) and self.show(trip, self.ann)["me"], {"status": "going"})


class WaitingMail(ServerTest):
    """A mail service that is down, so that emails wait in the queue."""
    sender = "flaky_sender"

    def setUp(self):
        self.sent, self.down = [], False

        def send(message):
            if self.down:
                raise OSError("down")
            self.sent.append(message)
            if message["kind"] == "login":  # where the test helpers look
                self.app.mailer._write_to_outbox(message)

        sys.modules[self.sender] = types.SimpleNamespace(send=send)
        self.addCleanup(sys.modules.pop, self.sender)
        super().setUp()

    def test_waiting_mail_follows_the_new_address_but_old_links_are_dropped(self):
        ann_id, ann = self.member("Ann A")
        trip = self.trip()
        self.down = True
        self.signup(trip, ann)
        self.ok("POST", "/login/request", {"email": "ann@example.org"})
        self.sent.clear()
        self.down = False
        self.ok("PATCH", f"/members/{ann_id}", {"email": NEW}, self.boss)
        self.app.mailer.flush()
        self.assertEqual([(m["kind"], m["to"]) for m in self.sent], [("going", NEW)])


if __name__ == "__main__":
    unittest.main()
