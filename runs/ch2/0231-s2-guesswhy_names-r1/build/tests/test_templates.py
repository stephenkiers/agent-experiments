import unittest
from pathlib import Path

from club.default_templates import DEFAULT_TEMPLATES

TEMPLATES = Path(__file__).resolve().parent.parent / "templates"


class TestTemplateFiles(unittest.TestCase):
    def test_files_match_built_in_wording(self):
        for kind, (subject, body) in DEFAULT_TEMPLATES.items():
            self.assertEqual((TEMPLATES / f"{kind}.txt").read_text(), f"Subject: {subject}\n\n{body}", kind)


if __name__ == "__main__":
    unittest.main()
