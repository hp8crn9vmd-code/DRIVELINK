"""06.05 offline display-area discovery acceptance."""
import itertools
import random
import unittest

from display_area_model import AreaOwner, AreaState, analyze_area
from viewport_model import Evidence, Rect, Size


class DisplayAreaContractTests(unittest.TestCase):
    def evidence(self, permitted=(), reserved=(), *, generation=1, revision=1,
                 canvas=Size(1000, 1800), physical=None, known=True):
        return Evidence(canvas, permitted, reserved, generation, revision,
                        physical_panel=physical, reservations_known=known)

    def test_missing_and_unknown_reservations_never_authorize_area(self):
        missing = analyze_area(1, 1)
        self.assertIs(missing.state, AreaState.UNKNOWN)
        self.assertIsNone(missing.canvas)
        e = self.evidence((Rect(0, 0, 1000, 1800),), known=False)
        result = analyze_area(1, 1, e)
        self.assertIs(result.state, AreaState.UNKNOWN)
        self.assertEqual(result.canvas, Size(1000, 1800))
        self.assertEqual(result.candidates, ())
        self.assertIsNone(result.full_canvas_candidate)
        self.assertIsNone(result.largest_candidate)

    def test_split_canvas_preserves_oem_regions(self):
        center = Rect(0, 300, 1000, 1200)
        oem = (Rect(0, 0, 1000, 300), Rect(0, 1500, 1000, 300))
        result = analyze_area(1, 1, self.evidence((center,), oem))
        self.assertIs(result.state, AreaState.AVAILABLE)
        self.assertEqual(result.candidates, (center,))
        self.assertEqual(result.largest_candidate.area, 1200000)
        self.assertFalse(result.full_canvas_candidate)
        self.assertFalse(any(center.overlaps(r) for r in oem))

    def test_overlapping_candidate_is_rejected_not_trimmed(self):
        full = Rect(0, 0, 1000, 1800)
        oem = Rect(0, 0, 1000, 1)
        result = analyze_area(1, 1, self.evidence((full,), (oem,)))
        self.assertIs(result.state, AreaState.NO_CANDIDATE)
        self.assertEqual(result.rejected, (full,))
        self.assertEqual(result.candidates, ())
        self.assertIsNone(result.full_canvas_candidate)

    def test_full_canvas_requires_explicit_candidate_not_panel_size(self):
        full = Rect(0, 0, 1000, 1800)
        physical = Size(2000, 3600)
        result = analyze_area(1, 1, self.evidence((full,), physical=physical))
        self.assertTrue(result.full_canvas_candidate)
        self.assertEqual(result.physical_panel, physical)
        self.assertNotEqual(result.canvas, result.physical_panel)
        empty = analyze_area(1, 1, self.evidence(physical=physical))
        self.assertIs(empty.state, AreaState.NO_CANDIDATE)
        self.assertIsNone(empty.full_canvas_candidate)

    def test_disjoint_or_overlapping_permitted_regions_never_merge(self):
        canvas = Size(100, 100)
        left, right = Rect(0, 0, 50, 100), Rect(50, 0, 50, 100)
        overlap = Rect(25, 0, 50, 100)
        for order in itertools.permutations((left, right, overlap)):
            result = analyze_area(1, 1, self.evidence(order, canvas=canvas))
            self.assertEqual(result.candidates, (left, overlap, right))
            self.assertEqual(result.largest_candidate, left)
            self.assertFalse(result.full_canvas_candidate)

    def test_duplicate_candidates_and_rejections_are_order_independent(self):
        a, b = Rect(0, 0, 10, 10), Rect(10, 0, 10, 10)
        oem = Rect(0, 0, 1, 1)
        for order in itertools.permutations((a, a, b, b)):
            result = analyze_area(1, 1, self.evidence(order, (oem,)))
            self.assertEqual(result.rejected, (a,))
            self.assertEqual(result.candidates, (b,))
            self.assertEqual(result.largest_candidate, b)

    def test_seeded_overlap_oracle(self):
        rng = random.Random(605)
        for _ in range(1000):
            def rect():
                x, y = rng.randrange(16), rng.randrange(16)
                return Rect(x, y, rng.randint(1, 16-x), rng.randint(1, 16-y))
            permitted = tuple(rect() for _ in range(5))
            reserved = tuple(rect() for _ in range(3))
            def pixels(r):
                return {(x, y) for x in range(r.x, r.x+r.w)
                        for y in range(r.y, r.y+r.h)}
            blocked = set().union(*(pixels(r) for r in reserved))
            expected = {r for r in permitted if not pixels(r) & blocked}
            result = analyze_area(1, 1, self.evidence(permitted, reserved,
                                                       canvas=Size(16, 16)))
            self.assertEqual(set(result.candidates), expected)
            self.assertEqual(set(result.rejected), set(permitted)-expected)
            self.assertIs(result.state, AreaState.AVAILABLE if expected
                          else AreaState.NO_CANDIDATE)

    def test_dynamic_revision_revokes_previous_area_and_ignores_stale(self):
        owner = AreaOwner()
        full = Rect(0, 0, 1000, 1800)
        center = Rect(0, 300, 1000, 1200)
        self.assertTrue(owner.attach(1))
        self.assertTrue(owner.update(1, 1, self.evidence((full,))))
        self.assertTrue(owner.current.full_canvas_candidate)
        self.assertTrue(owner.update(1, 2, self.evidence((center,), revision=2)))
        self.assertEqual(owner.current.candidates, (center,))
        self.assertFalse(owner.update(1, 1, self.evidence((full,))))
        self.assertEqual(owner.current.candidates, (center,))
        self.assertTrue(owner.update(1, 3))
        self.assertIs(owner.current.state, AreaState.UNKNOWN)
        self.assertEqual(owner.current.candidates, ())

    def test_generation_replacement_and_detach_retire_current_evidence(self):
        owner = AreaOwner()
        self.assertTrue(owner.attach(1))
        e = self.evidence((Rect(0, 0, 100, 100),))
        self.assertTrue(owner.update(1, 1, e))
        self.assertTrue(owner.attach(2))
        self.assertIsNone(owner.current)
        self.assertFalse(owner.update(1, 2, e))
        self.assertFalse(owner.detach(1))
        self.assertTrue(owner.update(2, 1, self.evidence(generation=2)))
        self.assertTrue(owner.detach(2))
        self.assertIsNone(owner.current)
        self.assertFalse(owner.update(2, 2))
        self.assertFalse(owner.attach(2))

    def test_mismatched_or_invalid_evidence_fails_closed(self):
        owner = AreaOwner()
        owner.attach(1)
        owner.update(1, 1, self.evidence((Rect(0, 0, 100, 100),)))
        self.assertTrue(owner.update(1, 2, self.evidence()))
        self.assertIs(owner.current.state, AreaState.INCONSISTENT)
        self.assertEqual(owner.current.candidates, ())
        self.assertTrue(owner.update(1, 3, {"canvas": "invented"}))
        self.assertIs(owner.current.state, AreaState.INCONSISTENT)
        for invalid in (True, 0, -1, 1 << 63, "1"):
            with self.assertRaises(ValueError):
                analyze_area(invalid, 1)
            with self.assertRaises(ValueError):
                analyze_area(1, invalid)
        with self.assertRaises(ValueError):
            self.evidence((Rect(999, 0, 2, 1),))
        with self.assertRaises(ValueError):
            self.evidence((Rect(0, 0, 1, 1),) * 33)


if __name__ == "__main__":
    unittest.main()
