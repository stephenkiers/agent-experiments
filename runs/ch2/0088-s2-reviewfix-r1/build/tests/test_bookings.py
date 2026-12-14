"""Places, guests and the waiting list."""
from __future__ import annotations

import json

from support import BOSS, ServiceTestCase


class WaitingList(ServiceTestCase):
    def test_moves_up_in_queue_order(self) -> None:
        trip = self.trip()
        ann, bob, cat = self.members("Ann Archer", "Bob Bell", "Cat Cole")
        self.assertEqual(self.act(trip, "signup", ann)[1], {"status": "going"})
        self.assertEqual(self.act(trip, "signup", bob)[1], {"status": "waiting", "position": 1})
        self.assertEqual(self.act(trip, "signup", cat)[1], {"status": "waiting", "position": 2})
        self.assertEqual(self.act(trip, "dropout", ann)[0], 200)
        self.assertEqual(self.going(trip), [bob.id])
        self.assertEqual(self.waiting(trip), [cat.id])
        self.assertEqual([m["to"] for m in self.mails("promoted")], [bob.email])

    def test_party_too_big_is_passed_over_but_keeps_its_place(self) -> None:
        trip = self.trip(places=2)
        ann, bob, cat, dan = self.members("Ann Archer", "Bob Bell", "Cat Cole", "Dan Dunn")
        self.act(trip, "signup", ann)
        self.act(trip, "signup", bob)
        self.act(trip, "signup", cat, guest_name="Gus")
        self.act(trip, "signup", dan)
        self.act(trip, "dropout", ann)
        self.assertEqual(self.going(trip), [bob.id, dan.id])
        self.act(trip, "dropout", bob)
        self.act(trip, "dropout", dan)
        self.assertEqual(self.going(trip), [cat.id])
        self.assertEqual(self.show(trip)["places_taken"], 2)

    def test_a_shorter_late_window_promotes_without_a_request(self) -> None:
        trip = self.trip()
        ann, bob = self.members("Ann Archer", "Bob Bell")
        self.act(trip, "signup", ann)
        self.act(trip, "signup", bob)
        config = self.data / "config.json"
        settings = json.loads(config.read_text())
        config.write_text(json.dumps(dict(settings, late_window_hours=48)))
        self.clock("2027-05-19T00:00:00Z")
        self.act(trip, "dropout", ann)
        self.assertEqual(self.going(trip), [])
        config.write_text(json.dumps(dict(settings, late_window_hours=24)))
        self.wait_for(lambda: self.going(trip) == [bob.id])


class LateWindow(ServiceTestCase):
    def test_place_goes_to_first_to_accept(self) -> None:
        trip = self.trip()
        ann, bob, cat = self.members("Ann Archer", "Bob Bell", "Cat Cole")
        for person in (ann, bob, cat):
            self.act(trip, "signup", person)
        self.clock("2027-05-19T20:00:00Z")
        self.act(trip, "dropout", ann)
        self.assertEqual(self.going(trip), [])
        self.assertEqual({m["to"] for m in self.mails("place_free")}, {bob.email, cat.email})
        self.assertEqual(self.act(trip, "accept", cat)[1], {"status": "going"})
        self.assertEqual(self.act(trip, "accept", bob)[0], 409)

    def test_pair_is_told_how_to_take_a_single_place(self) -> None:
        trip = self.trip()
        ann, bob = self.members("Ann Archer", "Bob Bell")
        self.act(trip, "signup", ann)
        self.act(trip, "signup", bob, guest_name="Gus")
        self.clock("2027-05-19T20:00:00Z")
        self.act(trip, "dropout", ann)
        self.assertEqual([m["to"] for m in self.mails("place_free_for_one")], [bob.email])
        self.assertEqual(self.act(trip, "accept", bob)[0], 409)
        self.assertEqual(self.act(trip, "accept", bob, without_guest=True)[1],
                         {"status": "going"})

    def test_organisers_hear_even_when_nobody_is_waiting(self) -> None:
        trip = self.trip()
        ann = self.member("Ann Archer")
        self.act(trip, "signup", ann)
        self.clock("2027-05-19T20:00:00Z")
        self.ok("DELETE", f"/members/{ann.id}")
        alert = self.mails("organiser_alert", BOSS)
        self.assertEqual(len(alert), 1)
        self.assertIn("Nobody is waiting", alert[0]["body"])

    def test_club_contact_hears_if_a_trip_has_no_contacts(self) -> None:
        trip = self.trip()
        ann = self.member("Ann Archer")
        self.act(trip, "signup", ann)
        self.ok("PATCH", f"/trips/{trip}", {"contacts": []})
        self.clock("2027-05-19T20:00:00Z")
        self.act(trip, "dropout", ann)
        self.assertEqual(len(self.mails("organiser_alert", BOSS)), 1)


class Guests(ServiceTestCase):
    def test_refused_when_full_leaving_booking_unchanged(self) -> None:
        trip, ann = self.trip(), self.member("Ann Archer")
        self.act(trip, "signup", ann)
        self.assertEqual(self.act(trip, "signup", ann, guest_name="Gus")[0], 409)
        self.assertEqual(self.going(trip), [ann.id])

    def test_can_be_renamed_keeping_both_places(self) -> None:
        trip = self.trip(places=2)
        ann, bob = self.members("Ann Archer", "Bob Bell")
        self.act(trip, "signup", ann, guest_name="Gus")
        self.act(trip, "signup", bob)
        self.assertEqual(self.act(trip, "guest", ann, guest_name="Gina")[0], 200)
        self.assertEqual(self.show(trip)["going"][0]["guest_name"], "Gina")
        self.assertEqual(self.waiting(trip), [bob.id])
        self.assertEqual(self.ok("GET", "/log")["log"][-1]["action"], "guest.rename")


class Privacy(ServiceTestCase):
    def test_members_see_short_names_and_no_phones(self) -> None:
        trip = self.trip(places=2)
        ann, bob, cat = self.members("Ann Archer", "Bob Bell", "Cat Cole")
        for person in (ann, bob, cat):
            self.act(trip, "signup", person)
        self.assertEqual(self.show(trip, ann.session)["going"],
                         [{"name": "Bob B.", "guests": 0}])
        outsider = self.show(trip, cat.session)
        self.assertNotIn("going", outsider)
        self.assertNotIn("0700", json.dumps(outsider))

    def test_first_organiser_does_not_show_their_address(self) -> None:
        self.assertEqual(self.ok("GET", "/me")["name"], "Organiser")
