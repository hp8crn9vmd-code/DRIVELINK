"""Cross-suite evidence classification acceptance for the viewport adapter."""
import unittest

from area_evidence_adapter import classify_area
from discovery_evidence_model import Classification, Origin, Status
from viewport_model import Evidence, Rect, Size


class AreaEvidenceIntegrationTests(unittest.TestCase):
    def test_explicit_split_area_is_inferred_not_physical_permission(self):
        center = Rect(0, 300, 1000, 1200)
        fixture = Evidence(Size(1000, 1800), (center,),
                           (Rect(0, 0, 1000, 300), Rect(0, 1500, 1000, 300)),
                           1, 1, reservations_known=True)
        result = classify_area(1, 1, fixture)
        self.assertIs(result.candidate_rectangles.classification, Classification.INFERRED)
        self.assertIs(result.candidate_rectangles.origin, Origin.AREA_FIXTURE)
        self.assertEqual(result.candidate_rectangles.value, (center,))
        self.assertEqual(result.candidate_rectangles.unit, "canvas-pixels")
        self.assertIs(result.full_canvas_candidate.value, False)
        self.assertIs(result.physical_screen_permission.classification, Classification.UNKNOWN)

    def test_unknown_empty_and_conflict_have_distinct_status(self):
        canvas = Size(100, 100)
        rect = Rect(0, 0, 100, 100)
        unknown = classify_area(1, 1, Evidence(canvas, (rect,), (), 1, 1))
        empty = classify_area(1, 1, Evidence(canvas, (rect,), (rect,), 1, 1,
                                             reservations_known=True))
        conflict = classify_area(1, 2, Evidence(canvas, (rect,), (), 1, 1,
                                                reservations_known=True))
        self.assertIs(unknown.candidate_rectangles.status, Status.UNAVAILABLE)
        self.assertIs(empty.candidate_rectangles.status, Status.EMPTY)
        self.assertIs(conflict.candidate_rectangles.status, Status.CONFLICT)
        for result in (unknown, empty, conflict):
            self.assertIsNone(result.full_canvas_candidate.value)
            self.assertIsNone(result.physical_screen_permission.value)

    def test_explicit_full_canvas_still_does_not_grant_physical_screen(self):
        canvas = Size(100, 100)
        full = Rect(0, 0, 100, 100)
        fixture = Evidence(canvas, (full,), (), 3, 7, physical_panel=canvas,
                           reservations_known=True)
        result = classify_area(3, 7, fixture)
        self.assertEqual((result.generation, result.revision), (3, 7))
        self.assertIs(result.full_canvas_candidate.value, True)
        self.assertIs(result.full_canvas_candidate.classification, Classification.INFERRED)
        self.assertIs(result.physical_screen_permission.status, Status.UNAVAILABLE)
        self.assertIs(classify_area(4, 7, fixture).candidate_rectangles.status,
                      Status.CONFLICT)


if __name__ == "__main__":
    unittest.main()
