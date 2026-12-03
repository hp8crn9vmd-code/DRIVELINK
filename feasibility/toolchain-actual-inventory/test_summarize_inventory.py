import unittest
from summarize_inventory import summarize

class InventoryTests(unittest.TestCase):
    def test_missing_deduplicated_without_losing_scopes(self):
        def row(name):
            return {"configuration":name,"unresolved":[{"requested":"g:a:1"}],
                    "outsideReviewedPins":["g:b:2"],"error":None}
        result=summarize({"status":"INVENTORIED_NOT_APPROVED","configurations":[row("a"),row("b")]})
        self.assertEqual(result["requested_or_unreviewed"],{"g:a:1":["a","b"],"g:b:2":["a","b"]})
        self.assertEqual(len(result["blocked_configurations"]),2)
    def test_incomplete_inventory_rejected(self):
        for report in ({"status":"INCOMPLETE_NOT_APPROVED"},{"status":"INVENTORIED_NOT_APPROVED","configurations":[]}):
            with self.assertRaises(ValueError):
                summarize(report)
