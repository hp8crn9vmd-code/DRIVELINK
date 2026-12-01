"""06.04 contract tests for exact frame geometry and evidence separation."""
import itertools
import unittest
from math import gcd

from protocol_information_model import ProtocolState
from screen_geometry_model import FrameGeometry, Orientation, analyze_geometry
from session_model import Session, State

VERSION = bytes.fromhex("444c533101000000020100")
READY = bytes.fromhex("444c53310300000000")
STOP = bytes.fromhex("444c53310500000000")


def packet(w, h, fps=30):
    return bytes.fromhex("444c53310200000006") + b"".join(
        n.to_bytes(2, "big") for n in (w, h, fps))


class ScreenGeometryContractTests(unittest.TestCase):
    def ready(self, w, h, fps=30, session=None, start=0):
        s = Session() if session is None else session
        g = s.attach(start)
        s.receive(g, start + 1, VERSION)
        s.authorization_outcome(g, start + 2, granted=True)
        s.receive(g, start + 3, packet(w, h, fps))
        self.assertIs(s.state, State.READY)
        return s, g

    def test_common_ratios_are_exact_in_both_directions(self):
        cases = ((640, 480, (4, 3)), (1280, 1024, (5, 4)),
                 (1920, 1080, (16, 9)), (1920, 1200, (8, 5)),
                 (2160, 1080, (2, 1)), (2340, 1080, (13, 6)),
                 (2400, 1080, (20, 9)), (2520, 1080, (7, 3)),
                 (3200, 900, (32, 9)), (2560, 1080, (64, 27)))
        for w, h, ratio in cases:
            for a, b, expected in ((w, h, ratio), (h, w, ratio[::-1])):
                s, g = self.ready(a, b)
                frame = analyze_geometry(g, s).declared_frame
                self.assertEqual((frame.width, frame.height), (a, b))
                self.assertEqual(frame.aspect_ratio, expected)
                self.assertIs(frame.orientation, Orientation.LANDSCAPE if a > b
                              else Orientation.PORTRAIT)

    def test_square_and_extreme_fixture_bounds(self):
        for side in (1, 720, 1080, 4096):
            f = FrameGeometry(side, side)
            self.assertIs(f.orientation, Orientation.SQUARE)
            self.assertEqual(f.aspect_ratio, (1, 1))
            self.assertEqual(f.pixel_count, side * side)
        self.assertEqual(FrameGeometry(4096, 1).aspect_ratio, (4096, 1))
        self.assertEqual(FrameGeometry(1, 4096).aspect_ratio, (1, 4096))
        self.assertEqual(FrameGeometry(4096, 4096).pixel_count, 16777216)

    def test_nonstandard_ratios_never_snap_to_presets(self):
        for w, h in ((1921, 1080), (1366, 768), (4095, 4096), (1081, 1080)):
            f = FrameGeometry(w, h)
            a, b = f.aspect_ratio
            self.assertEqual(a * h, b * w)
            self.assertEqual(gcd(a, b), 1)
        self.assertEqual(FrameGeometry(1366, 768).aspect_ratio, (683, 384))

    def test_exact_ratio_invariants_over_grid(self):
        for w, h in itertools.product(range(1, 129), repeat=2):
            f = FrameGeometry(w, h)
            a, b = f.aspect_ratio
            self.assertEqual(a * h, b * w)
            self.assertEqual(gcd(a, b), 1)
            self.assertEqual(FrameGeometry(h, w).aspect_ratio, (b, a))
            self.assertEqual(f.pixel_count, w * h)

    def test_strict_dimension_types_and_bounds(self):
        for invalid in (None, True, False, 0, -1, 4097, 1.0, "1", float("inf")):
            for pair in ((invalid, 1), (1, invalid)):
                with self.assertRaises(ValueError):
                    FrameGeometry(*pair)

    def test_no_physical_dimensions_rotation_or_viewport_inferred(self):
        for w, h in ((720, 1280), (1280, 720), (1080, 1080)):
            s, g = self.ready(w, h)
            report = analyze_geometry(g, s)
            self.assertIs(report.state, ProtocolState.DECLARED)
            self.assertEqual(report.source, "synthetic-dls1")
            for field in ("physical_screen_size", "physical_orientation",
                          "rotation_degrees", "pixel_aspect_ratio", "permitted_viewport"):
                self.assertIsNone(getattr(report, field))

    def test_no_frame_until_complete_valid_declaration(self):
        s = Session()
        g = s.attach(0)
        for stage in (State.VERSION, State.AUTHORIZATION_PENDING, State.CAPABILITY):
            self.assertIs(s.state, stage)
            report = analyze_geometry(g, s)
            self.assertIs(report.state, ProtocolState.PENDING)
            self.assertIsNone(report.declared_frame)
            if stage is State.VERSION:
                s.receive(g, 1, VERSION)
            elif stage is State.AUTHORIZATION_PENDING:
                s.authorization_outcome(g, 2, granted=True)
        data = packet(720, 1280)
        for i, byte in enumerate(data[:-1]):
            s.receive(g, i + 3, bytes([byte]))
            self.assertIsNone(analyze_geometry(g, s).declared_frame)
        s.receive(g, len(data) + 2, data[-1:])
        self.assertEqual(analyze_geometry(g, s).declared_frame, FrameGeometry(720, 1280))

    def test_terminal_and_inconsistent_evidence_has_no_frame(self):
        for event in ("detach", "timeout", "stop", "invalid"):
            s, g = self.ready(720, 1280)
            s.receive(g, 4, READY)
            if event == "detach":
                s.detach(g, 5)
            elif event == "timeout":
                s.tick(g, s.deadline)
            elif event == "stop":
                s.receive(g, 5, STOP)
            else:
                s.geometry = (0, 1280, 30)
            report = analyze_geometry(g, s)
            self.assertIs(report.state, ProtocolState.INCONSISTENT if event == "invalid"
                          else ProtocolState.TERMINAL)
            self.assertIsNone(report.declared_frame)

    def test_reconnect_requires_new_geometry_and_rejects_old_generation(self):
        s, g = self.ready(720, 1280)
        old = analyze_geometry(g, s)
        new = s.attach(10)
        self.assertIsNone(analyze_geometry(new, s).declared_frame)
        s.receive(g, 11, packet(720, 1280))
        self.assertIsNone(analyze_geometry(new, s).declared_frame)
        s.receive(new, 11, VERSION)
        s.authorization_outcome(new, 12, granted=True)
        s.receive(new, 13, packet(1280, 720))
        self.assertEqual(analyze_geometry(new, s).declared_frame, FrameGeometry(1280, 720))
        stale = analyze_geometry(g, s)
        self.assertIs(stale.state, ProtocolState.UNKNOWN)
        self.assertTrue(stale.ignored_generation)
        self.assertIsNone(stale.declared_frame)
        self.assertEqual(old.declared_frame, FrameGeometry(720, 1280))

    def test_read_only_and_fps_independence(self):
        for fps in (1, 30, 60):
            s, g = self.ready(1920, 1080, fps)
            before = (s.now, s.deadline, s.state, s.geometry, bytes(s.decoder.buffer))
            report = analyze_geometry(g, s)
            self.assertEqual(report.declared_frame, FrameGeometry(1920, 1080))
            self.assertEqual(before, (s.now, s.deadline, s.state, s.geometry,
                                      bytes(s.decoder.buffer)))
        self.assertIs(analyze_geometry(1, None).state, ProtocolState.UNKNOWN)
        with self.assertRaises(ValueError):
            analyze_geometry(True, None)


if __name__ == "__main__":
    unittest.main()
