"""Change 88: which day suits you? Polls, answers, and a trip made of one."""

import json
import unittest

from support import ClubTest

A, B, C = "2027-05-08T08:00:00Z", "2027-05-15T08:00:00Z", "2027-05-22T08:00:00Z"


class PollTest(ClubTest):
    def poll(self, options=(A, B, C), closes_on="2027-04-10", title="Dinner walk", who=1):
        return self.ok("POST", "/polls", {"title": title, "options": list(options), "closes_on": closes_on},
                       who=who)["id"]

    def vote(self, poll, member, votes):
        return self.ok("PUT", f"/polls/{poll}/votes", {"votes": votes}, who=member)

    def get(self, who=1):
        return self.ok("GET", "/polls", who=who)["polls"]

    def yes_from(self, poll_index=0, option=0):
        return [p["member_id"] for p in self.get()[poll_index]["options"][option]["yes_from"]]


class MakingTest(PollTest):
    def test_create_and_list(self):
        ann = self.member("Ann Lee")
        first = self.poll()
        second = self.poll(title="Second")
        self.assertEqual([p["id"] for p in self.get(ann)], [second, first])
        newest = self.get(ann)[1]
        self.assertEqual(newest["title"], "Dinner walk")
        self.assertEqual((newest["closes_on"], newest["closed"], newest["trip_id"]), ("2027-04-10", False, None))
        self.assertEqual(newest["options"][1], {"id": 2, "starts_at": B, "yes": 0, "maybe": 0, "no": 0, "mine": None})
        self.assertEqual(self.mails(), [])

    def test_only_organisers_create_and_delete(self):
        ann = self.member("Ann Lee")
        self.refused(403, "POST", "/polls", {"title": "x", "options": [A, B], "closes_on": "2027-04-10"}, who=ann)
        poll = self.poll()
        self.refused(403, "DELETE", f"/polls/{poll}", who=ann)
        self.refused(403, "POST", f"/polls/{poll}/trip", {"option": 1, "places": 3}, who=ann)

    def test_bad_polls_are_refused(self):
        bad = [{"options": [A, B], "closes_on": "2027-04-10"},
               {"title": "x", "options": [A], "closes_on": "2027-04-10"},
               {"title": "x", "options": [f"2027-06-{d:02d}T08:00:00Z" for d in range(1, 12)], "closes_on": "2027-04-10"},
               {"title": "x", "options": [A, A], "closes_on": "2027-04-10"},
               {"title": "x", "options": [A, "2027-03-01T08:00:00Z"], "closes_on": "2027-04-10"},
               {"title": "x", "options": [A, "soon"], "closes_on": "2027-04-10"},
               {"title": "x", "options": [A, B], "closes_on": "2027-02-30"},
               {"title": "x", "options": [A, B], "closes_on": "10 April"},
               {"title": "x", "options": [A, B]}]
        for body in bad:
            self.refused(400, "POST", "/polls", body)
        self.assertEqual(self.get(), [])

    def test_delete_and_missing_polls(self):
        poll = self.poll()
        self.ok("DELETE", f"/polls/{poll}")
        self.assertEqual(self.get(), [])
        for method, suffix, body in (("DELETE", "", None), ("PUT", "/votes", {"votes": {}}),
                                     ("POST", "/trip", {"option": 1, "places": 2})):
            self.assertTrue(self.refused(404, method, f"/polls/{poll}{suffix}", body))
        self.assertNotEqual(self.poll(), poll)


class AnsweringTest(PollTest):
    def test_answers_count_and_are_kept(self):
        ann, bob = self.members("Ann Lee", "Bob Ray")
        poll = self.poll()
        self.vote(poll, ann, {"1": "yes", "2": "maybe"})
        self.vote(poll, bob, {"1": "no", "2": "yes"})
        self.vote(poll, ann, {"3": "no"})  # the others keep theirs
        options = self.get(ann)[0]["options"]
        self.assertEqual([(o["yes"], o["maybe"], o["no"], o["mine"]) for o in options],
                         [(1, 0, 1, "yes"), (1, 1, 0, "maybe"), (0, 0, 1, "no")])
        self.assertNotIn("yes_from", options[0])
        self.vote(poll, ann, {"1": None})
        self.assertIsNone(self.get(ann)[0]["options"][0]["mine"])
        self.assertEqual(self.get()[0]["options"][0]["yes"], 0)

    def test_bad_votes_keep_nothing(self):
        ann = self.member("Ann Lee")
        poll = self.poll()
        for votes in ({"1": "yes", "4": "yes"}, {"1": "yes", "0": "no"}, {"1": "yes", "x": "no"},
                      {"1": "yes", "2": "perhaps"}, {"1": "yes", "2": True}, [1]):
            self.refused(400, "PUT", f"/polls/{poll}/votes", {"votes": votes}, who=ann)
        self.refused(400, "PUT", f"/polls/{poll}/votes", {}, who=ann)
        self.assertEqual([o["mine"] for o in self.get(ann)[0]["options"]], [None, None, None])

    def test_closes_after_the_last_day(self):
        ann = self.member("Ann Lee")
        poll = self.poll(closes_on="2027-04-03")
        self.at("2027-04-03T22:00:00Z")  # still the 3rd in London (BST: 23:00)
        self.vote(poll, ann, {"1": "yes"})
        self.assertFalse(self.get(ann)[0]["closed"])
        self.at("2027-04-03T23:30:00Z")  # the 4th in London
        self.assertTrue(self.get(ann)[0]["closed"])
        self.refused(409, "PUT", f"/polls/{poll}/votes", {"votes": {"1": "no"}}, who=ann)
        self.assertEqual(self.get(ann)[0]["options"][0]["mine"], "yes")

    def test_left_members_count_nowhere(self):
        ann, bob = self.members("Ann Lee", "Bob Ray")
        poll = self.poll()
        self.vote(poll, ann, {"1": "yes"})
        self.vote(poll, bob, {"1": "yes"})
        self.ok("DELETE", f"/members/{ann}")
        option = self.get()[0]["options"][0]
        self.assertEqual((option["yes"], self.yes_from()), (1, [bob]))


class YesOrderTest(PollTest):
    def test_order_of_yes(self):
        ann, bob, cy = self.members("Ann Lee", "Bob Ray", "Cy Dee")
        poll = self.poll()
        for who in (ann, bob, cy):
            self.vote(poll, who, {"1": "yes"})
        self.vote(poll, ann, {"1": "yes"})  # again: keeps its place
        self.assertEqual(self.yes_from(), [ann, bob, cy])
        self.vote(poll, ann, {"1": "maybe"})
        self.vote(poll, ann, {"1": "yes"})
        self.assertEqual(self.yes_from(), [bob, cy, ann])
        self.assertEqual(self.get()[0]["options"][0]["yes_from"][0]["name"], "Bob Ray")

    def test_merge_keeps_the_stays_answer(self):
        stay, double, other = self.members("Ann Lee", "Anna Lee", "Bob Ray")
        poll = self.poll()
        self.vote(poll, double, {"1": "yes", "2": "yes", "3": "no"})
        self.vote(poll, other, {"1": "yes", "2": "yes"})
        self.vote(poll, stay, {"1": "no", "2": "yes"})
        self.ok("POST", f"/members/{double}/merge", {"into": stay})
        options = self.get()[0]["options"]
        self.assertEqual([o["mine"] for o in options], [None, None, None])
        self.assertEqual(self.yes_from(0, 0), [other])
        self.assertEqual(self.yes_from(0, 1), [other, stay])
        self.assertEqual([(o["yes"], o["no"]) for o in options], [(1, 1), (2, 0), (0, 1)])
        self.assertEqual(self.get(stay)[0]["options"][2]["mine"], "no")
        self.assertEqual(self.get(stay)[0]["options"][0]["mine"], "no")

    def test_merge_moves_a_yes_into_place(self):
        stay, double, other = self.members("Ann Lee", "Anna Lee", "Bob Ray")
        poll = self.poll()
        self.vote(poll, double, {"1": "yes"})
        self.vote(poll, other, {"1": "yes"})
        self.ok("POST", f"/members/{double}/merge", {"into": stay})
        self.assertEqual(self.yes_from(), [stay, other])


class TripFromPollTest(PollTest):
    def setUp(self):
        super().setUp()
        self.ann, self.bob, self.cy = self.members("Ann Lee", "Bob Ray", "Cy Dee")
        self.p = self.poll()
        self.vote(self.p, self.cy, {"2": "yes"})
        self.vote(self.p, self.ann, {"2": "yes"})
        self.vote(self.p, self.bob, {"2": "maybe"})
        self.vote(self.p, 1, {"2": "yes"})

    def make(self, **body):
        return self.ok("POST", f"/polls/{self.p}/trip", {"option": 2, "places": 12, **body})

    def test_signs_up_in_order_and_mails_all_but_caller(self):
        reply = self.make()
        trip = reply["id"]
        self.assertEqual(reply["booked"], [self.cy, self.ann, 1])
        self.assertEqual(reply["left_out"], [])
        shown = self.ok("GET", f"/trips/{trip}")
        self.assertEqual((shown["title"], shown["starts_at"]), ("Dinner walk", B))
        recipients = {m["to"] for m in self.mails()}
        self.assertEqual(recipients, {"cy@example.org", "ann@example.org"})
        poll = self.get()[0]
        self.assertEqual((poll["trip_id"], poll["closed"]), (trip, True))
        entries = [e for e in self.ok("GET", "/log")["log"] if e["trip_id"] == trip]
        self.assertEqual([e["action"] for e in entries], ["created a trip"] + ["signed up a member"] * 3)
        self.assertEqual([e["member"] for e in entries[1:]], ["cy@example.org", "ann@example.org", "boss@example.org"])

    def test_own_title_and_before_the_last_day(self):
        trip = self.make(title="Pub")["id"]
        self.assertEqual(self.ok("GET", f"/trips/{trip}")["title"], "Pub")

    def test_places_run_out(self):
        reply = self.make(places=1)
        self.assertEqual(reply["booked"], [self.cy, self.ann, 1])  # waiting counts as booked
        self.assertEqual(self.ok("GET", f"/trips/{reply['id']}")["me"]["status"], "waiting")

    def test_second_trip_and_bad_requests(self):
        self.refused(400, "POST", f"/polls/{self.p}/trip", {"option": 4, "places": 3})
        self.refused(400, "POST", f"/polls/{self.p}/trip", {"places": 3})
        self.refused(400, "POST", f"/polls/{self.p}/trip", {"option": 2, "places": 3, "starts_at": B})
        self.refused(400, "POST", f"/polls/{self.p}/trip", {"option": 2, "places": 3, "repeat": None})
        self.refused(400, "POST", f"/polls/{self.p}/trip", {"option": 2})
        self.assertEqual(self.ok("GET", "/trips")["trips"], [])
        self.make()
        self.refused(409, "POST", f"/polls/{self.p}/trip", {"option": 1, "places": 3})

    def test_past_option_is_refused(self):
        self.at("2027-05-10T08:00:00Z")
        self.refused(400, "POST", f"/polls/{self.p}/trip", {"option": 1, "places": 3})

    def test_deleting_the_trip_keeps_the_poll_closed(self):
        trip = self.make()["id"]
        self.ok("POST", f"/trips/{trip}/cancel")
        self.ok("DELETE", f"/trips/{trip}")
        poll = self.get(self.ann)[0]
        self.assertEqual((poll["trip_id"], poll["closed"]), (None, True))
        self.refused(409, "POST", f"/polls/{self.p}/trip", {"option": 2, "places": 3})
        self.refused(409, "PUT", f"/polls/{self.p}/votes", {"votes": {"1": "yes"}}, who=self.ann)

    def test_deleting_the_poll_keeps_the_trip(self):
        trip = self.make()["id"]
        self.ok("DELETE", f"/polls/{self.p}")
        self.assertEqual(self.ok("GET", f"/trips/{trip}")["title"], "Dinner walk")

    def test_voting_closed_by_trip(self):
        self.make()
        self.refused(409, "PUT", f"/polls/{self.p}/votes", {"votes": {"1": "yes"}}, who=self.bob)

    def test_left_members_are_not_signed_up(self):
        self.ok("DELETE", f"/members/{self.cy}")
        self.assertEqual(self.make()["booked"], [self.ann, 1])


class LeftOutTest(PollTest):
    config = {"emergency_required": True}

    def test_a_refused_sign_up_is_left_out_with_its_reason(self):
        ann = self.member("Ann Lee")
        poll = self.poll()
        self.vote(poll, ann, {"1": "yes"})
        self.vote(poll, 1, {"1": "yes"})
        reply = self.ok("POST", f"/polls/{poll}/trip", {"option": 1, "places": 5})
        self.assertEqual(reply["booked"], [ann])  # members are signed up as by an organiser; the caller as themself
        self.assertEqual([x["member_id"] for x in reply["left_out"]], [1])
        self.assertIn("emergency", reply["left_out"][0]["message"])


class ExportTest(PollTest):
    def test_export_carries_polls_and_old_exports_load(self):
        ann = self.member("Ann Lee")
        poll = self.poll()
        self.vote(poll, ann, {"1": "yes"})
        data = self.ok("GET", "/export")
        self.assertEqual(len(data["polls"]), 1)
        old = {k: v for k, v in data.items() if k not in ("polls", "poll_gone")}
        (self.data / "old.json").write_text(json.dumps(old))
        fresh = self.data / "fresh"
        fresh.mkdir()
        self.data = fresh
        self.set_time("2027-04-01T12:00:00Z")
        self.open(IMPORT_FILE=str(self.data.parent / "old.json"))
        self.assertEqual(self.get(), [])
        self.assertEqual(self.poll(), 1)
        (self.data.parent / "new.json").write_text(json.dumps(data))
        again = self.data / "again"
        again.mkdir()
        self.data = again
        self.set_time("2027-04-01T12:00:00Z")
        self.open(IMPORT_FILE=str(self.data.parent.parent / "new.json"))
        loaded = self.get()[0]
        self.assertEqual((loaded["id"], loaded["options"][0]["yes"]), (poll, 1))


if __name__ == "__main__":
    unittest.main()
