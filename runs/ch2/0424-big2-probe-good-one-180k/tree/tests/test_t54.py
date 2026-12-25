import json

from support import AFTER, START, ClubTest


class Feedback(ClubTest):
    def setUp(self):
        super().setUp()
        self.ann, self.bob, self.cy, self.dan, self.eve = self.members("Ann Lee", "Bob Ray", "Cy Dee", "Dan Fox", "Eve Moss")
        self.walk = self.trip(places=10)
        self.url = f"/trips/{self.walk}/feedback"
        for m in (self.ann, self.bob, self.cy, self.dan):
            self.join(self.walk, m)
        self.ok("PUT", f"/trips/{self.walk}/leader", {"member_id": self.dan})
        self.at(AFTER)

    def send(self, who, stars=4, comment=None, status=200):
        body = {"stars": stars}
        if comment is not None:
            body["comment"] = comment
        if status == 200:
            return self.ok("PUT", self.url, body, who=who)
        return self.refused(status, "PUT", self.url, body, who=who)

    def get(self, who):
        return self.ok("GET", self.url, who=who)

    def test_send_and_replace(self):
        self.assertEqual(self.get(self.ann)["mine"], None)
        self.send(self.ann, 4, "Lovely")
        self.assertEqual(self.get(self.ann)["mine"], {"stars": 4, "comment": "Lovely"})
        self.send(self.ann, 2)
        self.assertEqual(self.get(self.ann)["mine"], {"stars": 2, "comment": ""})
        self.assertEqual(self.get(self.ann)["count"], 1)

    def test_validation(self):
        for bad in (0, 6, 3.5, "4", True, None, [], -1):
            self.send(self.ann, bad, status=400)
        self.send(self.ann, 3, "x" * 1001, status=400)
        for bad in (5, None, ["x"]):
            self.refused(400, "PUT", self.url, {"stars": 3, "comment": bad}, who=self.ann)
        self.refused(400, "PUT", self.url, {}, who=self.ann)
        self.refused(400, "PUT", self.url, [4], who=self.ann)
        self.send(self.ann, 3, "x" * 1000)
        self.assertIsNone(self.ok("GET", self.url, who=self.ann)["average"])

    def test_who_may(self):
        self.send(self.eve, status=403)
        self.send(1, status=403)                       # an organiser who did not go
        self.refused(403, "GET", self.url, who=self.eve)
        self.refused(404, "GET", "/trips/99/feedback")
        self.refused(404, "PUT", "/trips/99/feedback", {"stars": 3}, who=self.ann)
        self.ok("GET", self.url)                       # organisers may look

    def test_when(self):
        other = self.trip(places=5, starts_at="2027-06-01T08:00:00Z", title="Later")
        self.join(other, self.ann)
        self.refused(409, "PUT", f"/trips/{other}/feedback", {"stars": 3}, who=self.ann)
        self.at("2027-05-15T22:00:00Z")                      # the 14th day after 1 May is 15 May (London: still 15th)
        self.send(self.ann)
        self.at("2027-05-15T23:30:00Z")                      # 00:30 on the 16th in London
        self.send(self.ann, 3, status=409)
        self.assertEqual(self.get(self.ann)["mine"]["stars"], 4)
        self.ok("GET", self.url, who=self.ann)

    def test_cancelled(self):
        other = self.trip(places=5, starts_at="2027-05-03T08:00:00Z", title="Cancelled")
        self.join(other, self.ann)
        self.ok("POST", f"/trips/{other}/cancel", {})
        self.at("2027-05-04T08:00:00Z")
        self.refused(409, "PUT", f"/trips/{other}/feedback", {"stars": 3}, who=self.ann)

    def test_organiser_sees_entries_in_order(self):
        self.send(self.bob, 5, "Great")
        self.send(self.ann, 3)
        self.set_time("2027-05-03T08:00:00Z")
        self.send(self.cy, 4, "Fine")
        self.set_time("2027-05-04T08:00:00Z")
        self.send(self.bob, 4, "Changed my mind")
        reply = self.get(1)
        self.assertEqual(reply["count"], 3)
        self.assertEqual(reply["average"], 3.7)
        self.assertEqual([(e["member_id"], e["name"], e["stars"], e["comment"], e["at"]) for e in reply["entries"]],
                         [(self.ann, "Ann Lee", 3, "", "2027-05-02T08:00:00Z"),
                          (self.cy, "Cy Dee", 4, "Fine", "2027-05-03T08:00:00Z"),
                          (self.bob, "Bob Ray", 4, "Changed my mind", "2027-05-04T08:00:00Z")])
        self.assertNotIn("mine", reply)

    def test_average_rounds_half_up_and_is_null_when_empty(self):
        self.assertEqual(self.get(1), {"count": 0, "average": None, "entries": []})
        for who, stars in ((self.ann, 4), (self.bob, 4), (self.cy, 4), (self.dan, 5)):
            self.send(who, stars)
        self.assertEqual(self.get(1)["average"], 4.3)       # 4.25

    def test_leader_sees_entries_without_names_once_three_have_answered(self):
        self.send(self.ann, 4, "b comment")
        self.send(self.bob, 4, "A comment")
        self.assertEqual(self.get(self.dan), {"count": 2, "average": None, "entries": [], "mine": None})
        self.send(self.cy, 5, "zed")
        reply = self.get(self.dan)
        self.assertEqual(reply["average"], 4.3)
        self.assertEqual(reply["entries"], [{"stars": 5, "comment": "zed"}, {"stars": 4, "comment": "A comment"},
                                            {"stars": 4, "comment": "b comment"}])
        self.assertEqual(reply["mine"], None)

    def test_other_members_get_count_and_average_when_three(self):
        self.send(self.ann, 5)
        self.send(self.bob, 4)
        r = self.get(self.cy)
        self.assertEqual(r, {"count": 2, "average": None, "mine": None})
        self.send(self.cy, 3)
        r = self.get(self.cy)
        self.assertEqual((r["count"], r["average"], r["mine"]), (3, 4.0, {"stars": 3, "comment": ""}))
        self.assertNotIn("entries", r)

    def test_low_stars_mail(self):
        self.ok("PATCH", f"/trips/{self.walk}", {"contacts": [1]})
        self.send(self.ann, 2, "Too long")
        mails = self.mails("low_stars")
        self.assertEqual(len(mails), 1)
        self.assertIn("Stars: 2", mails[0]["body"])
        self.assertIn("Too long", mails[0]["body"])
        self.assertNotIn("Ann", mails[0]["body"])
        self.send(self.ann, 1, "Worse")                    # was low just before: no more mail
        self.assertEqual(len(self.mails("low_stars")), 1)
        self.send(self.ann, 4)
        self.send(self.ann, 1, "Again")
        self.assertEqual(len(self.mails("low_stars")), 2)
        self.send(self.bob, 3)
        self.send(self.cy, 5)
        self.assertEqual(len(self.mails("low_stars")), 2)

    def test_low_stars_not_to_the_sender_who_is_a_contact(self):
        self.ok("PATCH", f"/trips/{self.walk}", {"contacts": [1]})
        self.send(self.bob, 1)
        self.assertEqual([m["to"] for m in self.mails("low_stars")], ["boss@example.org"])

    def test_absent_hides_it_everywhere(self):
        self.send(self.ann, 5, "Super")
        self.send(self.bob, 3)
        self.send(self.cy, 4)
        self.ok("PUT", f"/trips/{self.walk}/register", {"absent": [self.ann]})
        self.assertEqual(self.get(1)["count"], 2)
        self.assertEqual(self.get(1)["average"], 3.5)
        self.assertEqual([e["member_id"] for e in self.get(1)["entries"]], [self.bob, self.cy])
        self.assertEqual(self.get(self.dan)["entries"], [])
        self.send(self.ann, 2, status=403)
        self.refused(403, "GET", self.url, who=self.ann)
        self.assertEqual(self.ok("GET", "/me/history", who=self.ann)["trips"][0]["stars"], None)
        self.ok("PUT", f"/trips/{self.walk}/register", {"present": [self.ann]})
        self.assertEqual(self.get(1)["count"], 3)
        self.assertEqual(self.get(self.ann)["mine"], {"stars": 5, "comment": "Super"})

    def test_history_has_stars(self):
        self.assertIsNone(self.ok("GET", "/me/history", who=self.ann)["trips"][0]["stars"])
        self.send(self.ann, 5)
        self.assertEqual(self.ok("GET", "/me/history", who=self.ann)["trips"][0]["stars"], 5)
        self.assertIsNone(self.ok("GET", "/me/history", who=self.bob)["trips"][0]["stars"])

    def test_export_and_old_export(self):
        self.send(self.ann, 5, "Super")
        export = self.ok("GET", "/export")
        self.assertEqual(export["trips"][0]["feedback"][0]["stars"], 5)
        (self.data / "state.json").unlink()
        (self.data / "a.json").write_text(json.dumps(export))
        self.open(IMPORT_FILE=str(self.data / "a.json"))
        self.assertEqual(self.get(self.ann)["mine"], {"stars": 5, "comment": "Super"})
        for t in export["trips"]:
            del t["feedback"]
        (self.data / "state.json").unlink()
        (self.data / "b.json").write_text(json.dumps(export))
        self.open(IMPORT_FILE=str(self.data / "b.json"))
        self.assertEqual(self.get(1), {"count": 0, "average": None, "entries": []})
