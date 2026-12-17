"""Food on trips, checked end to end against a real server."""

import json
import os
import socket
import subprocess
import sys
import tempfile
import time
import unittest
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


class FoodTest(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.data = Path(folder.name)
        with socket.socket() as probe:
            probe.bind(("127.0.0.1", 0))
            port = probe.getsockname()[1]
        self.base = f"http://127.0.0.1:{port}"
        self.clock("2027-04-01T08:00:00Z")
        env = {**os.environ, "PORT": str(port), "DATA_DIR": folder.name, "ORGANISER_EMAIL": "org@club.example"}
        server = subprocess.Popen([sys.executable, "server.py"], cwd=ROOT, env=env)
        self.addCleanup(server.wait)
        self.addCleanup(server.kill)
        for _ in range(100):
            try:
                self.call("GET", "/health")
                break
            except OSError:
                time.sleep(0.05)
        self.org = self.log_in("org@club.example")
        self.ann_id = self.call("POST", "/members", {"email": "ann@club.example", "name": "Ann Lee"},
                                self.org, 201)["id"]
        self.ann = self.log_in("ann@club.example")
        self.trip = self.call("POST", "/trips", {"title": "Fells", "starts_at": "2027-05-01T08:00:00Z",
                                                 "places": 5}, self.org, 201)["id"]
        self.meals = f"/trips/{self.trip}/meals"

    def clock(self, moment):
        (self.data / "now.txt").write_text(moment)

    def call(self, method, path, body=None, session=None, expect=200):
        request = urllib.request.Request(self.base + path, method=method,
                                         data=None if body is None else json.dumps(body).encode())
        if session:
            request.add_header("Authorization", f"Bearer {session}")
        try:
            with urllib.request.urlopen(request) as reply:
                status, result = reply.status, json.load(reply)
        except urllib.error.HTTPError as error:
            status, result = error.code, json.load(error)
        self.assertEqual(status, expect, result)
        return result

    def mail(self, kind):
        found = [json.loads(path.read_text()) for path in sorted((self.data / "outbox").glob("*.json"))]
        return [letter for letter in found if letter["kind"] == kind]

    def log_in(self, email):
        self.call("POST", "/login/request", {"email": email})
        token = self.mail("login")[-1]["body"].split("token=")[1].split()[0]
        return self.call("POST", "/login", {"token": token})["session"]

    def add_dinner(self, *ingredients):
        return self.call("POST", self.meals, {"name": "Curry", "kind": "dinner",
                                              "ingredients": list(ingredients)}, self.org, 201)["id"]

    def shopping(self):
        return self.call("GET", f"/trips/{self.trip}/shopping", session=self.org)["items"]

    def test_shopping_follows_who_is_going_and_their_diet(self):
        rice = {"item": "rice", "per_person": 100, "unit": "g"}
        self.add_dinner(rice, {"item": "egg", "per_person": 0.5, "unit": "each"},
                        {"item": "tofu", "per_person": 80, "unit": "g", "diets": ["vegan"]})
        self.add_dinner({**rice, "item": "Rice", "per_person": 50})
        self.assertEqual(self.shopping(), [])
        self.call("PUT", "/diet", {"diet": "vegan"}, self.ann)
        self.call("POST", f"/trips/{self.trip}/signup", {"guest_name": "Bo"}, self.ann)
        self.call("POST", f"/trips/{self.trip}/signup", {}, self.org)
        self.assertEqual(self.shopping(), [{"item": "egg", "quantity": 2, "unit": "each"},
                                           {"item": "rice", "quantity": 450, "unit": "g"},
                                           {"item": "tofu", "quantity": 80, "unit": "g"}])
        meals = self.call("GET", self.meals, session=self.org)["meals"]
        self.assertEqual([meal["headcount"] for meal in meals], [3, 3])

    def test_contacts_are_warned_once_of_each_clash(self):
        self.call("PUT", "/diet", {"diet": "none", "allergies": ["Peanuts"]}, self.ann)
        meal = self.add_dinner({"item": "satay", "per_person": 30, "unit": "g", "allergens": ["peanut"]})
        self.assertEqual(self.mail("allergy"), [])  # nobody with that allergy is going yet
        self.call("POST", f"/trips/{self.trip}/signup", {}, self.ann)
        self.call("PATCH", f"{self.meals}/{meal}", {"name": "Stew"}, self.org)
        [letter] = self.mail("allergy")
        self.assertEqual(letter["to"], "org@club.example")
        self.assertIn("Ann Lee", letter["body"])
        self.call("PUT", "/diet", {"diet": "vegan"}, self.ann)  # allergies left out are kept
        self.assertEqual(self.call("GET", "/diet", session=self.ann)["allergies"], ["peanuts"])
        mine = self.call("GET", self.meals, session=self.ann)["meals"][0]
        self.assertEqual(mine["your_warnings"], [{"allergy": "peanuts", "item": "satay"}])
        self.assertNotIn("warnings", mine)
        self.clock("2027-04-29T09:00:00Z")
        self.call("GET", "/health")
        time.sleep(1)
        self.assertIn("allergies: peanuts", self.mail("reminder")[0]["body"])

    def test_refusals_and_removal(self):
        good = {"name": "Soup", "kind": "lunch", "ingredients": []}
        self.call("POST", self.meals, good, self.ann, 403)
        for bad in ({"item": "x", "per_person": "2", "unit": "g"}, {"item": "x", "per_person": 1, "unit": "kg"},
                    {"item": "x", "per_person": float("nan"), "unit": "g"}, "rice"):
            self.call("POST", self.meals, {**good, "ingredients": [bad]}, self.org, 400)
        self.call("PUT", "/diet", {"diet": "keto"}, self.ann, 400)
        meal = self.call("POST", self.meals, good, self.org, 201)["id"]
        self.call("DELETE", f"{self.meals}/{meal}", session=self.org)
        self.call("DELETE", f"{self.meals}/{meal}", session=self.org, expect=404)
        self.call("POST", f"/trips/{self.trip}/cancel", session=self.org)
        self.call("POST", self.meals, good, self.org, 409)


if __name__ == "__main__":
    unittest.main()
