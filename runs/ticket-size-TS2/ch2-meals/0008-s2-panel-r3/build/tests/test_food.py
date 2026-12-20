"""End-to-end checks of meals, diets and shopping: `python3 -m unittest discover tests`."""

import json
import os
import shutil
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
BOSS = "boss@club.example"


class FoodTest(unittest.TestCase):
    def setUp(self):
        self.data = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.data)
        (self.data / "config.json").write_text(json.dumps(
            {"diet_fallbacks": {"pescatarian": ["vegetarian", "vegan"]}}))
        self.clock("2027-04-01T08:00:00Z")
        self.start()
        self.boss = self.log_in(BOSS)
        self.ids, self.who = {}, {}
        for name in ("cook", "ann", "bob"):
            email = f"{name}@club.example"
            _, reply = self.call("POST", "/members", self.boss,
                                 {"email": email, "name": name.title(), "phone": "1"})
            self.ids[name] = reply["id"]
            self.who[name] = self.log_in(email)
        _, reply = self.call("POST", "/trips", self.boss,
                             {"title": "Snowdon", "starts_at": "2027-05-01T08:00:00Z", "places": 6})
        self.trip = f"/trips/{reply['id']}"

    # ----- helpers --------------------------------------------------------------------------

    def start(self):
        with socket.socket() as probe:
            probe.bind(("127.0.0.1", 0))
            self.port = probe.getsockname()[1]
        env = {**os.environ, "PORT": str(self.port), "DATA_DIR": str(self.data), "ORGANISER_EMAIL": BOSS}
        self.server = subprocess.Popen([sys.executable, "server.py"], cwd=ROOT, env=env)
        self.addCleanup(self.stop, self.server)
        for _ in range(100):
            try:
                if self.call("GET", "/health")[0] == 200:
                    return
            except OSError:
                time.sleep(0.05)
        self.fail("the server did not start")

    def stop(self, server):
        server.terminate()
        server.wait()

    def clock(self, now):
        (self.data / "now.txt").write_text(now)

    def call(self, method, path, session=None, body=None):
        request = urllib.request.Request(f"http://127.0.0.1:{self.port}{path}", method=method,
                                         data=None if body is None else json.dumps(body).encode())
        if session:
            request.add_header("Authorization", f"Bearer {session}")
        try:
            with urllib.request.urlopen(request, timeout=5) as response:
                return response.status, json.load(response)
        except urllib.error.HTTPError as error:
            return error.code, json.load(error)

    def mail(self, kind):
        files = sorted((self.data / "outbox").glob(f"*-{kind}.json"))
        return [json.loads(file.read_text()) for file in files]

    def log_in(self, email):
        self.call("POST", "/login/request", None, {"email": email})
        body = [m for m in self.mail("login") if m["to"] == email][-1]["body"]
        token = body.split("token=")[1].split()[0]
        return self.call("POST", "/login", None, {"token": token})[1]["session"]

    def join(self, *names):
        for name in names:
            self.call("POST", f"{self.trip}/signup", self.who[name], {})

    def add_meal(self, **extra):
        meal = {"name": "Curry", "kind": "dinner",
                "ingredients": [{"item": "rice", "per_person": 80, "unit": "g"},
                                {"item": "peanut butter", "per_person": 10, "unit": "g"}], **extra}
        status, reply = self.call("POST", f"{self.trip}/meals", self.boss, meal)
        self.assertEqual(status, 201, reply)
        return f"{self.trip}/meals/{reply['id']}"

    def meals(self, session):
        return self.call("GET", f"{self.trip}/meals", session)[1]

    def shopping(self):
        reply = self.call("GET", f"{self.trip}/shopping", self.boss)[1]
        return {line["item"]: line for line in reply["items"]}

    # ----- tests -----------------------------------------------------------------------------

    def test_who_sees_what(self):
        self.join("cook", "ann")
        self.call("PUT", "/diet", self.who["ann"],
                  {"diet": "vegan", "allergies": ["Peanuts"], "notes": "carries an EpiPen"})
        self.add_meal(cook=self.ids["cook"])
        organiser, cook, ann = (self.meals(s) for s in (self.boss, self.who["cook"], self.who["ann"]))
        self.assertEqual(cook["meals"][0]["allergy_flags"], [{"allergen": "peanut", "count": 1}])
        self.assertEqual(cook["meals"][0]["diet_counts"], {"none": 1, "vegan": 1})
        self.assertNotIn("people", cook)
        self.assertNotIn("allergy_flags", ann["meals"][0])
        self.assertNotIn("diet_counts", ann["meals"][0])
        self.assertEqual(organiser["people"][1]["allergies"], ["Peanuts"])
        for reply in (organiser, self.call("GET", "/export", self.boss)[1]):
            self.assertNotIn("EpiPen", json.dumps(reply))
        self.assertEqual(self.call("GET", "/diet", self.who["ann"])[1]["notes"], "carries an EpiPen")
        self.assertEqual(self.call("GET", f"{self.trip}/shopping", self.who["ann"])[0], 403)
        self.assertEqual(self.call("POST", f"{self.trip}/meals", self.who["ann"], {})[0], 403)

    def test_allergy_mail_once_until_it_goes_and_returns(self):
        self.join("cook", "ann")
        meal = self.add_meal(cook=self.ids["cook"])
        self.assertEqual(self.mail("meal_allergy"), [])
        self.call("PUT", "/diet", self.who["ann"], {"diet": "none", "allergies": ["groundnut"]})
        sent = self.mail("meal_allergy")
        self.assertEqual({m["to"] for m in sent}, {BOSS, "cook@club.example"})
        self.assertNotIn("Ann", json.dumps([[m["subject"], m["body"]] for m in sent]))
        self.meals(self.boss)
        self.assertEqual(len(self.mail("meal_allergy")), 2)
        self.call("POST", f"{meal}/attendance", self.who["ann"], {"eating": False})
        self.call("POST", f"{meal}/attendance", self.who["ann"], {"eating": True})
        self.assertEqual(len(self.mail("meal_allergy")), 4)

    def test_variants_fallbacks_guests_and_rounding(self):
        self.call("POST", f"{self.trip}/signup", self.who["ann"], {"guest_name": "Gil"})
        self.join("bob", "cook")
        self.call("PUT", "/diet", self.who["ann"], {"diet": "pescatarian"})
        self.call("PUT", "/diet", self.who["bob"], {"diet": "vegan"})
        self.add_meal(variants={"vegan": [{"item": "lentils", "per_person": 0.7, "unit": "each"}]})
        lines = self.shopping()
        self.assertEqual(lines["lentils"]["quantity"], 2)      # ann falls back, bob has it: 1.4
        self.assertEqual(lines["rice"]["quantity"], 200)       # guest and cook: 160

    def test_top_ups(self):
        self.join("cook", "ann")
        meal = self.add_meal(shopper=self.ids["cook"])
        self.assertEqual(self.call("POST", f"{self.trip}/shopping/done", self.who["cook"])[0], 200)
        self.call("POST", f"{meal}/attendance", self.who["ann"], {"eating": False})
        self.assertEqual((self.shopping()["rice"]["quantity"], self.shopping()["rice"]["top_up"]), (200, 0))
        self.assertEqual(self.mail("meal_top_up"), [])
        self.call("POST", f"{meal}/attendance", self.who["ann"], {"eating": True})
        self.join("bob")
        self.assertEqual(self.shopping()["rice"]["top_up"], 50)
        self.meals(self.boss)
        self.assertEqual([m["to"] for m in self.mail("meal_top_up")], ["cook@club.example"])
        self.call("POST", f"{self.trip}/dropout", self.who["bob"], {})
        self.assertEqual(self.shopping()["rice"]["top_up"], 0)
        self.join("bob")
        self.assertEqual(len(self.mail("meal_top_up")), 2)

    def test_cook_leaving_and_the_lock(self):
        self.join("cook", "ann")
        meal = self.add_meal(cook=self.ids["cook"], shopper=self.ids["cook"])
        self.call("POST", f"{self.trip}/dropout", self.who["cook"], {})
        self.assertEqual([m["to"] for m in self.mail("meal_cook_gone")], [BOSS])
        self.assertIsNone(self.meals(self.boss)["meals"][0]["cook"])
        self.clock("2027-04-29T08:00:00Z")
        self.assertEqual(self.call("PATCH", meal, self.boss, {"name": "Stew"})[0], 409)
        self.assertEqual(self.call("DELETE", meal, self.boss)[0], 409)
        self.assertEqual(self.call("PATCH", meal, self.boss, {"cook": self.ids["ann"]})[0], 200)
        self.assertEqual(self.call("PATCH", meal, self.boss, {"cook": self.ids["bob"]})[0], 409)

    def test_bad_input_and_restart(self):
        path = f"{self.trip}/meals"
        for amount in (0, -1, "2", float("inf"), float("nan"), True):
            body = {"name": "x", "kind": "y", "ingredients": [{"item": "a", "per_person": amount, "unit": "g"}]}
            self.assertEqual(self.call("POST", path, self.boss, body)[0], 400, amount)
        self.assertEqual(self.call("PUT", "/diet", self.boss, {"diet": "carnivore"})[0], 400)
        self.join("ann")
        self.add_meal()
        self.call("POST", f"{self.trip}/shopping/done", self.boss)
        before = (self.meals(self.boss), self.shopping())
        self.server.kill()
        self.server.wait()
        self.start()
        self.assertEqual((self.meals(self.boss), self.shopping()), before)


if __name__ == "__main__":
    unittest.main()
