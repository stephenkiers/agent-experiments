"""The wording of the mails added by the changes: the files in templates/ say what the built-in text says."""

import unittest
from pathlib import Path

from club import notices as tell
from club.wording import Wording
from support import HOME

NEW_KINDS = ("meal_cook", "no_bed", "reopened", "pay_late", "pay_late_contacts", "trip_sheet", "meal_moved")
FIELDS = {"name": "Ann", "trip_title": "Walk", "trip_time": "Saturday", "signed": "Boss", "club_name": "Club",
          "meal_name": "Stew", "brief": "Eating: 2", "person": "Bob", "what": "£1.00 to Cat", "pay_by": "Sunday",
          "sheet": "Walk\nAnn - Oak", "meal_date": "Sunday 2 May 2027", "note": "Please tell us again.\n\n"}


class NewWordingTest(unittest.TestCase):
    def test_every_new_kind_is_a_known_kind_with_a_template_file(self):
        for kind in NEW_KINDS:
            with self.subTest(kind=kind):
                self.assertIn(kind, tell.KINDS)
                self.assertTrue((HOME / "templates" / f"{kind}.txt").is_file())

    def test_files_and_built_in_wording_agree(self):
        from_files = Wording.read(HOME / "templates")
        built_in = Wording.read(Path("/nonexistent"))
        for kind in NEW_KINDS:
            with self.subTest(kind=kind):
                self.assertEqual(from_files.write(kind, FIELDS), built_in.write(kind, FIELDS))
                subject, body = from_files.write(kind, FIELDS)
                self.assertNotIn("$", subject + body)
