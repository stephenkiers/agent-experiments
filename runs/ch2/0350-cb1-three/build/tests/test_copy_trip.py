from .helpers import NOW, ClubTest

NEXT = "2027-06-01T08:00:00Z"


class CopyTripTest(ClubTest):
    def test_copy_takes_details_but_not_bookings_or_cancellation(self):
        second = self.member("second@example.org", organiser=True)
        walker = self.member("walker@example.org")
        old = self.trip(meeting_point="The church", places=1)
        self.call("PATCH", f"/trips/{old}", {"contacts": [second]})
        self.call("POST", f"/trips/{old}/signup", who="walker@example.org")
        self.call("POST", f"/trips/{old}/signup")
        self.call("POST", f"/trips/{old}/cancel")

        status, reply = self.call("POST", f"/trips/{old}/copy", {"starts_at": NEXT})

        self.assertEqual(status, 201)
        self.assertEqual(list(reply), ["id"])
        new = self.show(reply["id"])
        self.assertNotEqual(reply["id"], old)
        for key in ("title", "places", "meeting_point", "contacts"):
            self.assertEqual(new[key], self.show(old)[key], key)
        self.assertEqual(new["starts_at"], NEXT)
        self.assertFalse(new["cancelled"])
        self.assertEqual((new["going"], new["waiting"]), ([], []))
        self.assertEqual(self.show(old)["going"][0]["member_id"], walker)

    def test_refusals(self):
        old = self.trip()
        for body in ({}, {"starts_at": None}, {"starts_at": "soon"}, {"starts_at": 7},
                     {"starts_at": NOW}, {"starts_at": "2020-01-01T00:00:00Z"}):
            status, reply = self.call("POST", f"/trips/{old}/copy", body)
            self.assertEqual(status, 400, body)
            self.assertTrue(reply["message"])
        self.assertEqual(self.call("POST", "/trips/99/copy", {"starts_at": NEXT})[0], 404)
        self.member("walker@example.org")
        self.assertEqual(self.call("POST", f"/trips/{old}/copy", {"starts_at": NEXT}, who="walker@example.org")[0], 403)
        self.assertEqual(len(self.call("GET", "/trips")[1]["trips"]), 1)
