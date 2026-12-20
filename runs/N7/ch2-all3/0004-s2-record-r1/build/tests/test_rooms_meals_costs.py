"""Rooms, meals and trip costs, tested through the club office (no network or port needed).

Run from the repository root with:  python3 -m unittest discover -s tests -v
"""

from __future__ import annotations

import json
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from club.office import Caller  # noqa: E402
from club.refusals import Refusal  # noqa: E402
from club.startup import open_club  # noqa: E402

ORGANISER = "org@example.test"
START = "2027-05-01T08:00:00Z"
NAMES = {1: "Anna Adams", 2: "Ben Brown", 3: "Cara Clark", 4: "Dev Desai"}


class ClubTest(unittest.TestCase):
    def setUp(self) -> None:
        self.data = Path(tempfile.mkdtemp(prefix="club-test-"))
        self.set_time("2027-04-01T08:00:00Z")
        env = {"DATA_DIR": str(self.data), "ORGANISER_EMAIL": ORGANISER, "AUTH": "header"}
        self.office, _port = open_club(env, ROOT)
        self.org = Caller(None, ORGANISER)
        for number, name in NAMES.items():
            self.office.add_member(self.org, {"email": f"m{number}@example.test", "name": name,
                                              "phone": "0700", "organiser": False})
        self.trip = self.office.create_trip(self.org, {"title": "Hut weekend", "starts_at": START,
                                                       "places": 10})["id"]

    def set_time(self, text: str) -> None:
        (self.data / "now.txt").write_text(text)

    def caller(self, number: int) -> Caller:
        return Caller(None, f"m{number}@example.test")

    def member_id(self, number: int) -> int:
        return next(m.id for m in self.office.record.members.values() if m.email == f"m{number}@example.test")

    def mails(self, kind: str) -> list[dict]:
        folder = self.data / "outbox"
        if not folder.exists():
            return []
        messages = [json.loads(path.read_text()) for path in sorted(folder.glob("*.json"))]
        return [message for message in messages if message["kind"] == kind]

    def sign_up(self, numbers) -> None:
        for number in numbers:
            self.office.sign_up(self.caller(number), self.trip, {})

    def seated(self) -> dict:
        view = self.office.rooms_for(self.org, self.trip)
        return {room["name"]: [o["name"] for o in room["occupants"]] for room in view["rooms"]}


class RoomsTest(ClubTest):
    def setUp(self) -> None:
        super().setUp()
        self.office.set_rooms(self.org, self.trip, {"rooms": [
            {"name": "Loft", "beds": 2}, {"name": "Annex", "beds": 2}]})

    def test_rooms_fill_in_order_and_each_person_is_mailed_their_room(self):
        self.sign_up([1, 2, 3, 4])
        self.assertEqual(self.seated(), {"Loft": ["Anna Adams", "Ben Brown"],
                                         "Annex": ["Cara Clark", "Dev Desai"]})
        self.assertEqual(len(self.mails("room_placed")), 4)

    def test_more_people_than_beds_leaves_the_rest_unplaced_with_no_room(self):
        self.sign_up([1, 2, 3, 4])
        self.office.set_rooms(self.org, self.trip, {"rooms": [{"name": "Loft", "beds": 2}]})
        view = self.office.rooms_for(self.org, self.trip)
        self.assertEqual([p["name"] for p in view["unplaced"]], ["Cara Clark", "Dev Desai"])
        self.assertEqual(self.office.rooms_for(self.caller(3), self.trip), {"room": None, "mates": []})

    def test_a_settled_plan_does_not_move_anyone_when_someone_drops_out(self):
        self.sign_up([1, 2])
        self.office.drop_out(self.caller(1), self.trip, {})
        self.sign_up([3])
        self.assertEqual(self.seated()["Loft"], ["Ben Brown", "Cara Clark"])

    def test_mutual_bunkmate_is_preferred_and_a_one_sided_wish_does_nothing(self):
        self.office.set_rooms(self.org, self.trip, {"rooms": [{"name": "Loft", "beds": 1},
                                                              {"name": "Annex", "beds": 2}]})
        self.sign_up([1, 2, 4])                   # Anna fills Loft; Ben and Dev go to Annex
        self.office.set_bunkmates(self.caller(2), self.trip, {"with": ["m4@example.test"]})
        self.office.set_bunkmates(self.caller(4), self.trip, {"with": ["m2@example.test"]})  # mutual
        self.office.drop_out(self.caller(4), self.trip, {})
        self.office.set_rooms(self.org, self.trip, {"rooms": [{"name": "Loft", "beds": 2},
                                                              {"name": "Annex", "beds": 2}]})
        self.sign_up([4, 3])                      # Dev would take Loft first, but Ben is in Annex
        self.assertEqual(self.seated(), {"Loft": ["Anna Adams", "Cara Clark"],
                                         "Annex": ["Ben Brown", "Dev Desai"]})
        self.office.set_bunkmates(self.caller(3), self.trip, {"with": ["m1@example.test"]})  # one-sided
        self.assertEqual(self.office.rooms_for(self.caller(3), self.trip)["room"], "Loft")

    def test_too_many_bunkmates_is_refused_and_changes_nothing(self):
        self.sign_up([1])
        with self.assertRaises(Refusal) as refused:
            self.office.set_bunkmates(self.caller(1), self.trip, {"with": [
                "a@x.test", "b@x.test", "c@x.test", "d@x.test"]})
        self.assertEqual(refused.exception.status, 400)

    def test_organiser_placement_holds_and_a_full_room_is_refused(self):
        self.sign_up([1, 2, 3, 4])
        with self.assertRaises(Refusal) as refused:
            self.office.place_in_room(self.org, self.trip, {"member_id": self.member_id(4), "room": "Loft"})
        self.assertEqual(refused.exception.status, 409)
        self.office.drop_out(self.caller(2), self.trip, {})
        self.office.place_in_room(self.org, self.trip, {"member_id": self.member_id(4), "room": "Loft"})
        self.assertEqual(self.seated(), {"Loft": ["Anna Adams", "Dev Desai"], "Annex": ["Cara Clark"]})

    def test_members_cannot_set_rooms(self):
        with self.assertRaises(Refusal) as refused:
            self.office.set_rooms(self.caller(1), self.trip, {"rooms": []})
        self.assertEqual(refused.exception.status, 403)

    def test_a_member_sees_only_first_name_and_initial_of_room_mates(self):
        self.sign_up([1, 2])
        self.assertEqual(self.office.rooms_for(self.caller(1), self.trip),
                         {"room": "Loft", "mates": [{"name": "Ben B."}]})

    def test_export_carries_the_room_plan(self):
        self.sign_up([1, 2])
        exported = self.office.export(self.org)
        trip = next(t for t in exported["trips"] if t["id"] == self.trip)
        self.assertEqual(trip["cabins"]["seats"], {str(self.member_id(1)): "Loft",
                                                   str(self.member_id(2)): "Loft"})


class MealsTest(ClubTest):
    def setUp(self) -> None:
        super().setUp()
        self.sign_up([1, 2, 3])                   # Anna (no diet), Ben (vegan), Cara (vegetarian)
        self.office.set_diet(self.caller(2), {"diet": "vegan", "allergies": ["peanut"]})
        self.office.set_diet(self.caller(3), {"diet": "vegetarian"})

    def test_headcount_variants_fallbacks_and_shopping_rounding(self):
        self.office.add_meal(self.org, self.trip, {
            "name": "Chilli", "kind": "dinner",
            "ingredients": [{"item": "Rice", "per_person": 120, "unit": "g"},
                            {"item": "Beans", "per_person": 30, "unit": "g"}],
            "variants": {"vegan": [{"item": "Quorn", "per_person": 50, "unit": "g"}]},
        })
        meal = self.office.list_meals(self.org, self.trip)["meals"][0]
        self.assertEqual(meal["headcount"], 3)
        self.assertEqual(meal["diets"], {"none": 1, "vegan": 1, "vegetarian": 1})
        # Anna eats the main dish; Ben the vegan variant; Cara's vegetarian diet falls back to the vegan one
        items = {i["item"]: (i["quantity"], i["unit"]) for i in self.office.shopping(self.org, self.trip)["items"]}
        self.assertEqual(items, {"Rice": (150, "g"), "Beans": (50, "g"), "Quorn": (100, "g")})
        text = self.office.shopping_print(self.org, self.trip)["text"]
        self.assertTrue(text.startswith("Hut weekend\nGoing: 3\n\n"))
        self.assertIn("Quorn: 100 g", text)

    def test_allergy_conflict_mails_contacts_once_and_names_no_one(self):
        self.office.add_meal(self.org, self.trip, {
            "name": "Satay", "kind": "dinner",
            "ingredients": [{"item": "Peanut sauce", "per_person": 50, "unit": "ml", "allergens": ["Peanut"]}],
        })
        allergy = self.mails("meal_allergy")
        self.assertEqual(len(allergy), 1)
        self.assertEqual(allergy[0]["to"], ORGANISER)
        self.assertIn("peanut", allergy[0]["body"])
        self.assertNotIn("Ben", allergy[0]["body"])
        self.office.change_meal(self.org, self.trip, 1, {"name": "Satay (no nuts)"})
        self.assertEqual(len(self.mails("meal_allergy")), 1)

    def test_members_cannot_add_meals_and_see_no_diet_detail(self):
        with self.assertRaises(Refusal) as refused:
            self.office.add_meal(self.caller(1), self.trip, {"name": "x", "kind": "lunch"})
        self.assertEqual(refused.exception.status, 403)
        self.office.add_meal(self.org, self.trip, {"name": "Soup", "kind": "lunch"})
        plain = self.office.list_meals(self.caller(1), self.trip)["meals"][0]
        self.assertNotIn("people", plain)
        self.assertNotIn("allergy_flags", plain)

    def test_skipping_a_meal_lowers_the_headcount_and_only_going_members_can_skip(self):
        self.office.add_meal(self.org, self.trip, {"name": "Soup", "kind": "lunch"})
        self.office.set_attendance(self.caller(1), self.trip, 1, {"eating": False})
        self.assertEqual(self.office.list_meals(self.org, self.trip)["meals"][0]["headcount"], 2)
        with self.assertRaises(Refusal) as refused:  # Dev never signed up for this trip
            self.office.set_attendance(self.caller(4), self.trip, 1, {"eating": False})
        self.assertEqual(refused.exception.status, 409)

    def test_meals_are_locked_before_the_start_but_a_cook_can_still_be_named(self):
        self.office.add_meal(self.org, self.trip, {"name": "Soup", "kind": "lunch"})
        self.set_time("2027-04-29T09:00:00Z")  # inside the 48 hours before the start
        with self.assertRaises(Refusal) as refused:
            self.office.change_meal(self.org, self.trip, 1, {"name": "Stew"})
        self.assertEqual(refused.exception.status, 409)
        self.office.change_meal(self.org, self.trip, 1, {"cook": self.member_id(1)})

    def test_a_cook_who_stops_going_is_cleared_and_the_contacts_are_mailed_once(self):
        self.office.add_meal(self.org, self.trip, {"name": "Soup", "kind": "lunch", "cook": self.member_id(1)})
        self.office.drop_out(self.caller(1), self.trip, {})
        self.assertIsNone(self.office.list_meals(self.org, self.trip)["meals"][0]["cook"])
        self.assertEqual(len(self.mails("meal_cook_gone")), 1)


class CostsTest(ClubTest):
    def setUp(self) -> None:
        super().setUp()
        self.sign_up([1, 2, 3])

    def test_costs_are_shared_and_odd_pennies_go_to_the_earliest_sign_ups(self):
        self.office.add_cost(self.caller(1), self.trip, {"description": "Minibus", "amount": "£10"})
        settlement = self.office.settlement(self.org, self.trip)
        owes = {share["name"]: share["owes_pence"] for share in settlement["shares"]}
        self.assertEqual(owes, {"Anna Adams": 334, "Ben Brown": 333, "Cara Clark": 333})
        self.assertEqual(sum(p["amount_pence"] for p in settlement["payments"]), 666)
        self.assertTrue(all(p["to"] == self.member_id(1) for p in settlement["payments"]))

    def test_amounts_are_read_as_people_type_them(self):
        for text in ["12.5", "12,50", "£ 12.50", 12.5, "$12"]:
            self.office.add_cost(self.caller(1), self.trip, {"description": "x", "amount": text})
        for bad in ["1,000", "12.345", "twelve", "12.", "1.2.3"]:
            with self.assertRaises(Refusal) as refused:
                self.office.add_cost(self.caller(1), self.trip, {"description": "x", "amount": bad})
            self.assertEqual(refused.exception.status, 400)

    def test_a_member_records_only_as_payer_and_changes_only_their_own_entries(self):
        with self.assertRaises(Refusal):
            self.office.add_cost(self.caller(1), self.trip,
                                 {"description": "x", "amount": "5", "paid_by": self.member_id(2)})
        cost_id = self.office.add_cost(self.caller(1), self.trip, {"description": "Fuel", "amount": "5"})[1]["id"]
        with self.assertRaises(Refusal) as refused:
            self.office.change_cost(self.caller(2), self.trip, cost_id, {"amount": "6"})
        self.assertEqual(refused.exception.status, 403)
        self.office.change_cost(self.caller(1), self.trip, cost_id, {"amount": "6"})
        self.assertEqual(self.office.list_costs(self.org, self.trip)["total_pence"], 600)
        self.assertEqual(len(self.office.cost_history(self.org, self.trip)["history"]), 2)

    def test_someone_who_did_not_go_sees_nothing(self):
        self.office.add_member(self.org, {"email": "late@example.test", "name": "Lee", "phone": "",
                                          "organiser": False})
        with self.assertRaises(Refusal) as refused:
            self.office.list_costs(Caller(None, "late@example.test"), self.trip)
        self.assertEqual(refused.exception.status, 403)

    def test_settling_waits_for_the_start_then_mails_each_debtor_once(self):
        self.office.add_cost(self.caller(1), self.trip, {"description": "Hut", "amount": "30"})
        with self.assertRaises(Refusal):
            self.office.settle(self.org, self.trip)
        self.set_time("2027-05-01T09:00:00Z")
        self.office.settle(self.org, self.trip)
        self.office.settle(self.org, self.trip)  # settling again sends nothing new
        owe = self.mails("owe")
        self.assertEqual(sorted(m["to"] for m in owe), ["m2@example.test", "m3@example.test"])
        self.assertTrue(all("Anna Adams" in m["body"] for m in owe))
        with self.assertRaises(Refusal) as refused:
            self.office.add_cost(self.caller(2), self.trip, {"description": "Too late", "amount": "1"})
        self.assertEqual(refused.exception.status, 409)
        self.office.reopen(self.org, self.trip)
        self.office.add_cost(self.caller(2), self.trip, {"description": "Fine", "amount": "1"})

    def test_a_late_dropout_still_shares_the_costs_but_leaves_the_bed(self):
        self.office.add_cost(self.caller(1), self.trip, {"description": "Minibus", "amount": "9"})
        self.set_time("2027-04-30T12:00:00Z")  # inside the 24-hour late window
        self.office.drop_out(self.caller(3), self.trip, {})
        settlement = self.office.settlement(self.org, self.trip)
        owes = {share["name"]: share["owes_pence"] for share in settlement["shares"]}
        self.assertEqual(owes["Cara Clark"], 300)
        self.assertEqual(sum(owes.values()), 900)
        self.assertEqual(self.office.rooms_for(self.caller(3), self.trip), {"room": None, "mates": []})


class RuleTest(ClubTest):
    """The harder rules: accessible rooms, groups that are never split, top-ups, restarts and bad settings."""

    def test_an_accessible_need_moves_an_ordinary_person_out_if_they_can_be_housed(self):
        self.office.set_rooms(self.org, self.trip, {"rooms": [
            {"name": "Loft", "beds": 1}, {"name": "Annex", "beds": 1}, {"name": "Ground", "beds": 1, "accessible": True}]})
        self.sign_up([2])                         # Ben: Loft
        self.sign_up([3])                         # Cara: Annex
        self.sign_up([4])                         # Dev: no ordinary bed left, so the accessible room
        self.office.drop_out(self.caller(3), self.trip, {})   # Annex is free again
        self.sign_up([1])                         # Anna: Annex
        self.office.set_bunkmates(self.caller(1), self.trip, {"accessible": True})
        self.assertEqual(self.seated(), {"Loft": ["Ben Brown"], "Annex": ["Dev Desai"],
                                         "Ground": ["Anna Adams"]})
        self.assertEqual([m["to"] for m in self.mails("room_moved") if m["to"] == "m4@example.test"],
                         ["m4@example.test"])

    def test_a_group_is_never_split_and_gets_no_bed_if_no_room_takes_it_whole(self):
        self.office.set_rooms(self.org, self.trip, {"rooms": [{"name": "Loft", "beds": 2},
                                                              {"name": "Annex", "beds": 1}]})
        self.sign_up([1, 3])                      # Loft is full
        self.sign_up([2])                         # Annex
        self.office.keep_together(self.org, self.trip, {"member_ids": [self.member_id(1), self.member_id(2)]})
        view = self.office.rooms_for(self.org, self.trip)
        self.assertEqual(sorted(p["name"] for p in view["unplaced"]), ["Anna Adams", "Ben Brown"])
        self.assertEqual(self.seated(), {"Loft": ["Cara Clark"], "Annex": []})

    def test_shopping_top_up_is_mailed_once_per_increase_and_a_drop_mails_nothing(self):
        self.sign_up([1, 2])
        self.office.add_meal(self.org, self.trip, {"name": "Pasta", "kind": "dinner",
                                                   "ingredients": [{"item": "Pasta", "per_person": 100,
                                                                    "unit": "g"}]})
        self.office.change_meal(self.org, self.trip, 1, {"shopper": self.member_id(1)})
        self.office.shopping_done(self.caller(1), self.trip)
        self.assertEqual(self.office.shopping(self.caller(1), self.trip)["top_up"], [])
        self.sign_up([3])                         # 300 g needed, 200 bought
        self.assertEqual(self.office.shopping(self.caller(1), self.trip)["top_up"],
                         [{"item": "Pasta", "quantity": 100, "unit": "g"}])
        self.assertEqual([m["to"] for m in self.mails("meal_topup")], ["m1@example.test"])
        self.office.drop_out(self.caller(3), self.trip, {})
        self.assertEqual(len(self.mails("meal_topup")), 1)
        self.sign_up([3])                         # the increase comes back: mailed again
        self.assertEqual(len(self.mails("meal_topup")), 2)

    def test_a_restart_sends_no_room_or_meal_mail_twice(self):
        self.office.set_rooms(self.org, self.trip, {"rooms": [{"name": "Loft", "beds": 2}]})
        self.sign_up([1, 2])
        before = len(list((self.data / "outbox").glob("*.json")))
        env = {"DATA_DIR": str(self.data), "ORGANISER_EMAIL": ORGANISER, "AUTH": "header"}
        restarted, _port = open_club(env, ROOT)
        restarted.tick()
        self.assertEqual(restarted.rooms_for(self.org, self.trip)["unplaced"], [])
        self.assertEqual(len(list((self.data / "outbox").glob("*.json"))), before)

    def test_a_bad_setting_stops_the_server_with_a_plain_line(self):
        from club.settings import StartupProblem

        data = Path(tempfile.mkdtemp(prefix="club-config-"))
        (data / "config.json").write_text(json.dumps({"cabin_fill": "sprea"}))
        env = {"DATA_DIR": str(data), "ORGANISER_EMAIL": ORGANISER, "AUTH": "header"}
        with self.assertRaises(StartupProblem) as problem:
            open_club(env, ROOT)
        self.assertIn("cabin fill", str(problem.exception))

    def test_an_unknown_diet_is_refused_and_none_is_always_allowed(self):
        with self.assertRaises(Refusal) as refused:
            self.office.set_diet(self.caller(1), {"diet": "pescatarian"})
        self.assertEqual(refused.exception.status, 400)
        self.office.set_diet(self.caller(1), {"diet": "none"})
        self.assertEqual(self.office.get_diet(self.caller(1))["diet"], "none")


if __name__ == "__main__":
    unittest.main()
