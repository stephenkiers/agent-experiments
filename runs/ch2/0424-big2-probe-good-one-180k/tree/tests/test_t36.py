from support import ClubTest


class Kit(ClubTest):
    config = {"trip_sheet_hour": 18}

    def setUp(self):
        super().setUp()
        self.ann, self.bob, self.cy = self.members("Ann Lee", "Bob Ray", "Cy Dee")
        self.walk = self.trip(places=2)
        self.url = f"/trips/{self.walk}"
        self.ok("PATCH", self.url, {"kit": [{"name": "Helmet", "count": 2}, {"name": "Ice axe", "count": 1}]})
        self.join(self.walk, self.ann)
        self.join(self.walk, self.bob)
        self.join(self.walk, self.cy)   # waiting

    def take(self, who, name, count, **more):
        return self.ok("POST", f"{self.url}/kit/take", {"name": name, "count": count, **more}, who=who)

    def kit(self, who=1):
        return self.ok("GET", f"{self.url}/kit", who=who)["kit"]

    def test_validation(self):
        for bad in ([{"name": "", "count": 1}], [{"name": "a\nb", "count": 1}], [{"name": "x" * 61, "count": 1}],
                    [{"name": "A", "count": 0}], [{"name": "A", "count": 1.5}], [{"name": "A", "count": True}],
                    [{"name": "A", "count": 1}, {"name": " a ", "count": 2}], "x", None, [3]):
            self.refused(400, "PATCH", self.url, {"kit": bad})
        self.refused(400, "POST", "/trips", {"title": "T", "starts_at": "2027-06-01T08:00:00Z", "places": 3,
                                              "kit": [{"name": "A", "count": 0}]})
        self.ok("PATCH", self.url, {"kit": []})
        self.assertEqual(self.ok("GET", self.url)["kit"], [])

    def test_listing(self):
        self.assertEqual(self.ok("GET", self.url, who=self.cy)["kit"],
                         [{"name": "Helmet", "count": 2, "free": 2}, {"name": "Ice axe", "count": 1, "free": 1}])
        self.take(self.ann, "helmet", 1)
        listed = self.ok("GET", "/trips", who=self.ann)["trips"][0]["kit"]
        self.assertEqual(listed[0], {"name": "Helmet", "count": 2, "free": 1})
        self.assertEqual(self.ok("GET", self.url, who=1)["kit"][0]["free"], 1)

    def test_taking_rules(self):
        self.take(self.ann, "Helmet", 1)
        self.refused(409, "POST", f"{self.url}/kit/take", {"name": "Helmet", "count": 2}, who=self.ann)
        self.refused(409, "POST", f"{self.url}/kit/take", {"name": "Ice axe", "count": 1}, who=self.cy)  # waiting
        self.take(self.bob, "Helmet", 1)
        self.take(self.bob, "Helmet", 1)   # same again changes nothing
        self.refused(404, "POST", f"{self.url}/kit/take", {"name": "Rope", "count": 1}, who=self.ann)
        for bad in (-1, 1.5, "1", True, None):
            self.refused(400, "POST", f"{self.url}/kit/take", {"name": "Helmet", "count": bad}, who=self.ann)
        self.refused(403, "POST", f"{self.url}/kit/take", {"name": "Helmet", "count": 0, "member_id": self.bob},
                     who=self.ann)
        self.take(self.ann, "helmet", 0)
        self.assertEqual(self.kit(self.ann)[0], {"name": "Helmet", "count": 2, "free": 1, "mine": 0})

    def test_guest_and_stock(self):
        guest = self.trip(places=5)
        gurl = f"/trips/{guest}"
        self.ok("PATCH", gurl, {"kit": [{"name": "Helmet", "count": 3}]})
        self.join(guest, self.ann, guest="Gus")
        self.join(guest, self.bob)
        self.ok("POST", f"{gurl}/kit/take", {"name": "Helmet", "count": 2}, who=self.ann)
        self.refused(409, "POST", f"{gurl}/kit/take", {"name": "Helmet", "count": 3}, who=self.ann)
        self.ok("POST", f"{gurl}/kit/take", {"name": "Helmet", "count": 1}, who=self.bob)
        self.refused(409, "POST", f"{gurl}/kit/take", {"name": "Helmet", "count": 1}, who=self.cy)

    def test_stock_short(self):
        self.take(self.ann, "Ice axe", 1)
        self.refused(409, "POST", f"{self.url}/kit/take", {"name": "Ice axe", "count": 1}, who=self.bob)

    def test_patch_conflicts(self):
        self.take(self.ann, "Helmet", 1)
        self.take(self.bob, "Helmet", 1)
        self.refused(409, "PATCH", self.url, {"kit": [{"name": "Helmet", "count": 1}]})
        self.refused(409, "PATCH", self.url, {"kit": [{"name": "Ice axe", "count": 1}], "title": "New"})
        self.assertEqual(self.ok("GET", self.url)["title"], "Peak walk")
        self.assertEqual(len(self.ok("GET", self.url)["kit"]), 2)
        self.ok("PATCH", self.url, {"kit": [{"name": "helmet", "count": 5}]})
        self.assertEqual(self.kit(self.ann), [{"name": "helmet", "count": 5, "free": 3, "mine": 1}])

    def test_who_sees_kit(self):
        self.take(self.ann, "Helmet", 1)
        self.refused(403, "GET", f"{self.url}/kit", who=self.cy)
        self.assertNotIn("taken_by", self.kit(self.ann)[0])
        self.assertEqual(self.kit(1)[0]["taken_by"], [{"member_id": self.ann, "name": "Ann Lee", "count": 1,
                                                      "returned": 0, "lost": 0, "out": 0, "kept_until": None}])
        self.take(self.bob, "Helmet", 1)
        self.assertEqual([t["member_id"] for t in self.kit(1)[0]["taken_by"]], [self.ann, self.bob])
        self.assertEqual(self.kit(1)[0]["mine"], 0)

    def test_organiser_acts_for_member(self):
        self.take(1, "Helmet", 1, member_id=self.ann)
        self.assertEqual(self.kit(self.ann)[0]["mine"], 1)
        entries = len(self.ok("GET", "/log")["log"])
        self.take(1, "Helmet", 1, member_id=self.ann)
        self.assertEqual(len(self.ok("GET", "/log")["log"]), entries)
        self.refused(409, "POST", f"{self.url}/kit/take", {"name": "Helmet", "count": 1, "member_id": self.cy}, who=1)

    def test_dropping_out_frees_kit(self):
        self.take(self.ann, "Helmet", 1)
        self.leave(self.walk, self.ann)
        self.assertEqual(self.kit(1)[0]["free"], 1)          # kept for a day (Change 85)
        self.ok("POST", f"{self.url}/kept/release", {"member_id": self.ann})
        self.assertEqual(self.kit(1)[0]["free"], 2)
        # cy moves up, and the freed helmet is not hers
        self.assertEqual(self.kit(self.cy)[0]["mine"], 0)

    def test_removed_member_frees_kit_even_when_cancelled(self):
        self.take(self.ann, "Helmet", 1)
        self.take(self.bob, "Helmet", 1)
        self.ok("POST", f"{self.url}/cancel")
        self.assertEqual(self.kit(1)[0]["free"], 2)       # cancelling frees everything (change 74)
        self.refused(409, "POST", f"{self.url}/kit/take", {"name": "Helmet", "count": 0}, who=self.ann)
        self.ok("DELETE", f"/members/{self.ann}")
        self.assertEqual(self.kit(1)[0]["free"], 2)
        self.ok("POST", f"{self.url}/restore")
        self.assertEqual(self.kit(self.bob)[0]["mine"], 0)
        self.assertEqual(self.kit(1)[0]["free"], 2)

    def test_cancel_and_restore_do_not_keep_kit(self):
        self.take(self.ann, "Helmet", 1)
        self.ok("POST", f"{self.url}/cancel")
        self.ok("POST", f"{self.url}/restore")
        self.assertEqual(self.kit(self.ann)[0]["mine"], 0)

    def test_started_trip_refuses(self):
        self.at("2027-05-01T09:00:00Z")
        self.refused(409, "POST", f"{self.url}/kit/take", {"name": "Helmet", "count": 1}, who=self.ann)

    def test_sheet_line(self):
        self.assertTrue(self.ok("GET", f"{self.url}/sheet")["text"].endswith("Allergies: none\nKit: none"))
        self.take(self.ann, "Ice axe", 1)
        self.take(self.bob, "Helmet", 1)
        self.assertTrue(self.ok("GET", f"{self.url}/sheet")["text"].endswith("\nKit: Helmet 1, Ice axe 1"))
        plain = self.trip(places=2)
        self.assertNotIn("Kit", self.ok("GET", f"/trips/{plain}/sheet")["text"])

    def test_copy_and_export(self):
        self.take(self.ann, "Helmet", 1)
        new = self.ok("POST", f"{self.url}/copy", {"starts_at": "2027-06-01T08:00:00Z", "with": ["arrangements"]})["id"]
        copied = self.ok("GET", f"/trips/{new}")["kit"]
        self.assertEqual(copied, [{"name": "Helmet", "count": 2, "free": 2},
                                  {"name": "Ice axe", "count": 1, "free": 1}])
        exported = [t for t in self.ok("GET", "/export")["trips"] if t["id"] == self.walk][0]
        self.assertEqual(exported["kit_taken"], {"helmet": {str(self.ann): 1}})
        old = {k: v for k, v in exported.items() if k not in ("kit", "kit_taken")}
        from club.records import Trip
        self.assertEqual(Trip.from_dict(old).kit, [])
