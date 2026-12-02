from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'tools'))
from site_views import problem_card


class ProblemCardTests(unittest.TestCase):
    def test_title_and_material_names_are_displayed_as_text(self):
        record = {
            'id': 'test-card', 'category': 'surface', 'title': 'A < B', 'summary': 'Print guide',
            'scope': {'materials': ['A & B']}, 'source_ids': ['reference'],
        }
        card = problem_card(record)
        self.assertIn('A &lt; B</a>', card)
        self.assertIn('A &amp; B</span>', card)
        self.assertIn('href="problems/test-card/"', card)
