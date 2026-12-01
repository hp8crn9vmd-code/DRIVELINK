"""Regression coverage for the serialized discovery owner."""
import unittest

from discovery_owner import DiscoveryOwner
from display_area_model import AreaState
from session_model import MAX_ID, State
from viewport_model import Evidence, Rect, Size

V = bytes.fromhex("444c533101000000020100")
C = bytes.fromhex("444c53310200000006050002d0001e")
R = bytes.fromhex("444c53310300000000")
H = bytes.fromhex("444c53310400000000")
S = bytes.fromhex("444c53310500000000")
BAD = bytes.fromhex("424144210100000000")
CANVAS = Size(100, 100)
FULL = Rect(0, 0, 100, 100)


class DiscoveryOwnerTests(unittest.TestCase):
    def active(self, owner=None, start=0):
        o = DiscoveryOwner() if owner is None else owner
        g = o.attach(start)
        o.receive(g, start + 1, V)
        o.authorization_outcome(g, start + 2, granted=True)
        o.receive(g, start + 3, C + R)
        self.assertIs(o.state, State.ACTIVE)
        return o, g

    def evidence(self, g, r, known=True):
        return Evidence(CANVAS, (FULL,), (), g, r, reservations_known=known)

    def populate(self, o, g, now=4):
        self.assertTrue(o.update_area(g, 1, now, self.evidence(g, 1), CANVAS))
        self.assertIsNotNone(o.layout)
        self.assertEqual(o.map_touch(g, 1, now, 50, 50), (50, 50))

    def assert_retired(self, o, g, now):
        self.assertIsNone(o.area)
        self.assertIsNone(o.layout)
        self.assertIsNone(o.map_touch(g, 1, now, 50, 50))
        self.assertFalse(o.update_area(g, 2, now, self.evidence(g, 2), CANVAS))

    def test_all_terminal_paths_retire_layout_automatically(self):
        for event in ("stop", "detach", "timeout", "eof", "bad", "partial-eof"):
            o, g = self.active()
            self.populate(o, g)
            if event == "stop":
                o.receive(g, 5, S)
            elif event == "detach":
                o.detach(g, 5)
            elif event == "timeout":
                o.tick(g, o.deadline)
            elif event == "eof":
                o.eof(g, 5)
            elif event == "bad":
                o.receive(g, 5, BAD)
            else:
                o.receive(g, 5, H[:4])
                o.eof(g, 6)
            self.assertIn(o.state, (State.CLOSED, State.BLOCKED))
            self.assert_retired(o, g, 1004)

    def test_pre_active_and_denied_authorization_never_produce_layout(self):
        o = DiscoveryOwner()
        g = o.attach(0)
        self.assertFalse(o.update_area(g, 1, 1, self.evidence(g, 1), CANVAS))
        o.receive(g, 2, V)
        o.authorization_outcome(g, 3, granted=False)
        self.assertIs(o.state, State.BLOCKED)
        self.assert_retired(o, g, 4)
        o = DiscoveryOwner()
        g = o.attach(0)
        o.receive(g, 1, V)
        o.authorization_outcome(g, 2, granted=True)
        o.receive(g, 3, C)
        self.assertIs(o.state, State.READY)
        self.assertFalse(o.update_area(g, 1, 4, self.evidence(g, 1), CANVAS))
        self.assertIsNone(o.map_touch(g, 1, 4, 50, 50))

    def test_newer_unknown_conflicting_or_missing_area_revokes_layout(self):
        for case in ("missing", "unknown", "wrong-revision", "bad-type", "no-logical"):
            o, g = self.active()
            self.populate(o, g)
            evidence = {"missing": None, "unknown": self.evidence(g, 2, False),
                        "wrong-revision": self.evidence(g, 1), "bad-type": {},
                        "no-logical": self.evidence(g, 2)}[case]
            self.assertTrue(o.update_area(g, 2, 5, evidence,
                                          None if case == "no-logical" else CANVAS))
            self.assertIsNone(o.layout)
            self.assertIsNone(o.map_touch(g, 1, 5, 50, 50))
            self.assertIsNone(o.map_touch(g, 2, 5, 50, 50))
            self.assertFalse(o.update_area(g, 1, 5, self.evidence(g, 1), CANVAS))
            self.assertTrue(o.update_area(g, 3, 6, self.evidence(g, 3), CANVAS))
            self.assertIsNotNone(o.layout)

    def test_invalid_rotation_retires_previous_layout_before_error(self):
        o, g = self.active()
        self.populate(o, g)
        with self.assertRaises(ValueError):
            o.update_area(g, 2, 5, self.evidence(g, 2), CANVAS, 45)
        self.assertEqual(o.revision, 2)
        self.assertIsNone(o.layout)
        self.assertIsNone(o.map_touch(g, 2, 5, 50, 50))

    def test_timeout_is_processed_before_current_area_or_touch(self):
        for action in ("area", "touch"):
            o, g = self.active()
            self.populate(o, g)
            deadline = o.deadline
            if action == "area":
                self.assertFalse(o.update_area(g, 2, deadline, self.evidence(g, 2), CANVAS))
            else:
                self.assertIsNone(o.map_touch(g, 1, deadline, 50, 50))
            self.assertEqual(o.reason, "timeout")
            self.assert_retired(o, g, deadline)

    def test_replacement_and_stale_callbacks_isolate_generations(self):
        o, g = self.active()
        self.populate(o, g)
        old = o.layout
        o, new = self.active(o, 10)
        self.assertIsNone(o.layout)
        self.assertEqual(o.revision, 0)
        self.populate(o, new, 14)
        current = o.layout
        o.receive(g, MAX_ID, BAD)
        o.detach(g, MAX_ID)
        o.tick(g, MAX_ID)
        self.assertFalse(o.update_area(g, 2, MAX_ID, self.evidence(g, 2), CANVAS))
        self.assertIsNone(o.map_touch(g, 1, MAX_ID, 50, 50))
        self.assertIs(o.layout, current)
        self.assertNotEqual(old.generation, current.generation)

    def test_revision_change_preserves_reserved_area_and_rejects_old_touch(self):
        o, g = self.active()
        self.populate(o, g)
        center = Rect(0, 20, 100, 80)
        reserved = Rect(0, 0, 100, 20)
        fixture = Evidence(CANVAS, (FULL, center), (reserved,), g, 2,
                           reservations_known=True)
        self.assertTrue(o.update_area(g, 2, 5, fixture, CANVAS))
        self.assertIs(o.area.state, AreaState.AVAILABLE)
        self.assertEqual(o.layout.viewport, center)
        self.assertFalse(o.layout.content.overlaps(reserved))
        self.assertIsNone(o.map_touch(g, 1, 5, 50, 50))
        self.assertIsNone(o.map_touch(g, 2, 5, 50, 10))
        self.assertIsNotNone(o.map_touch(g, 2, 5, 50, 50))

    def test_500_owner_reconnect_cycles(self):
        o = DiscoveryOwner()
        for i in range(500):
            t = i * 10
            o, g = self.active(o, t)
            self.populate(o, g, t + 4)
            o.receive(g, t + 5, S)
            self.assert_retired(o, g, t + 6)

    def test_clock_upper_boundary_retires_owner(self):
        o, g = self.active(start=MAX_ID - 1000)
        self.populate(o, g, MAX_ID - 1)
        self.assertIsNone(o.map_touch(g, 1, MAX_ID, 50, 50))
        self.assertEqual(o.reason, "timeout")
        self.assert_retired(o, g, MAX_ID)

    def test_invalid_attach_preserves_live_owner(self):
        o, g = self.active()
        self.populate(o, g)
        old = o.layout
        with self.assertRaises(ValueError):
            o.attach(MAX_ID)
        self.assertEqual(o.generation, g)
        self.assertIs(o.layout, old)


if __name__ == "__main__":
    unittest.main()
