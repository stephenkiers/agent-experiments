from support import TRIP_AT, ServerCase

CHURCH = "Car park by the church"


class MeetingPoint(ServerCase):
    def new_trip(self, **extra):
        return {"title": "Ridge walk", "starts_at": TRIP_AT, "places": 5, **extra}

    def point(self, t):
        """The meeting point as each way of reading a trip reports it."""
        listed = {x["id"]: x for x in self.ok("GET", "/trips", session=self.boss)["trips"]}
        one = self.view(t, self.boss)["meeting_point"]
        self.assertEqual(listed[t]["meeting_point"], one)
        return one

    def test_set_change_and_clear(self):
        t = self.ok("POST", "/trips", self.new_trip(meeting_point=CHURCH), self.boss)["id"]
        self.assertEqual(self.point(t), CHURCH)
        self.ok("PATCH", f"/trips/{t}", {"title": "Moor walk"}, self.boss)
        self.assertEqual(self.point(t), CHURCH)
        self.ok("PATCH", f"/trips/{t}", {"meeting_point": "Station"}, self.boss)
        self.assertEqual(self.point(t), "Station")
        self.ok("PATCH", f"/trips/{t}", {"meeting_point": ""}, self.boss)
        self.assertEqual(self.point(t), "")

    def test_empty_when_none_is_set(self):
        self.assertEqual(self.point(self.trip()), "")

    def test_kept_to_one_line(self):
        t = self.ok("POST", "/trips",
                    self.new_trip(meeting_point="  Car park\r\nby the church "), self.boss)["id"]
        self.assertEqual(self.point(t), CHURCH)

    def test_200_characters_is_the_most(self):
        t = self.ok("POST", "/trips", self.new_trip(meeting_point="x" * 200), self.boss)["id"]
        self.assertEqual(self.point(t), "x" * 200)
        self.refused("bad_request", "PATCH", f"/trips/{t}", {"meeting_point": "y" * 201}, self.boss)
        self.refused("bad_request", "POST", "/trips",
                     self.new_trip(meeting_point="y" * 201), self.boss)
        self.assertEqual(self.point(t), "x" * 200)
        self.assertEqual(len(self.ok("GET", "/trips", session=self.boss)["trips"]), 1)

    def test_only_text_is_accepted(self):
        t = self.ok("POST", "/trips", self.new_trip(meeting_point=CHURCH), self.boss)["id"]
        for value in (None, 7, True, ["Station"], {"at": "Station"}):
            self.refused("bad_request", "PATCH", f"/trips/{t}", {"meeting_point": value}, self.boss)
            self.refused("bad_request", "POST", "/trips",
                         self.new_trip(meeting_point=value), self.boss)
        self.assertEqual(self.point(t), CHURCH)
