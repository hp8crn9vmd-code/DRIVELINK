"""06.08 integrated discovery contracts, offline only.

The test harness coordinates separate session and viewport owners explicitly.
No physical endpoint binding, live discovery or production controller is tested.
"""
import itertools
import random
import unittest
from fractions import Fraction
from math import gcd

from area_evidence_adapter import classify_area
from discovery_evidence_model import Classification, LabCounterSample, Origin, Status, classify_discovery
from display_area_model import AreaOwner, AreaState, analyze_area
from media_capability_model import AudioFormat, AudioMode, Codec, MediaFixture, TouchMode, VideoMode
from protocol_information_model import ProtocolState, analyze_discovery
from screen_geometry_model import Orientation, analyze_geometry
from screen_identity_model import Observation, Resolution, Source, resolve_identity
from session_model import Session, State
from usb_information_model import Permission, ScanScope, ScanState, UsbRecord, UsbSnapshot
from viewport_model import Evidence, LayoutOwner, Rect, Size, plan

V = bytes.fromhex("444c533101000000020100")
R = bytes.fromhex("444c53310300000000")
STOP = bytes.fromhex("444c53310500000000")


def capability(w, h, fps):
    return bytes.fromhex("444c53310200000006") + b"".join(
        n.to_bytes(2, "big") for n in (w, h, fps))


class ScreenDiscoveryIntegrationTests(unittest.TestCase):
    def attach(self, w=1280, h=720, fps=30, session=None, t=0):
        s = Session() if session is None else session
        g = s.attach(t)
        s.receive(g, t+1, V)
        s.authorization_outcome(g, t+2, granted=True)
        s.receive(g, t+3, capability(w, h, fps)+R)
        self.assertIs(s.state, State.ACTIVE)
        return s, g

    def assert_no_hardware_claim(self, report):
        for field in (report.physical_screen_size, report.physical_screen_identity,
                      report.physical_orientation, report.actual_display_fps,
                      report.permitted_viewport):
            self.assertIs(field.classification, Classification.UNKNOWN)
            self.assertIsNone(field.value)
        self.assertFalse(report.activation_authorized)
        self.assertFalse(report.endpoint_binding_verified)

    def test_full_discovery_keeps_all_evidence_namespaces_separate(self):
        s, g = self.attach()
        usb = UsbSnapshot(g, ScanScope.ACCESSORY, (UsbRecord("fixture", Permission.GRANTED),))
        media = MediaFixture(g, (VideoMode(Codec.AVC, 1280, 720, 30),),
                             (AudioMode(48000, 2, AudioFormat.PCM16),), (TouchMode(1280, 720, 5),))
        discovery = analyze_discovery(g, s, usb)
        identity = resolve_identity(g, (
            discovery.usb.accessory_observation(),
            Observation(g, Source.SCREEN_DESCRIPTOR, "fixture"),
        ))
        self.assertIs(identity.resolution, Resolution.CANDIDATE)
        self.assertEqual(identity.screen_candidates, ((Source.SCREEN_DESCRIPTOR, "fixture"),))
        self.assertEqual(identity.endpoint_candidates, ((Source.USB_ACCESSORY, "fixture"),))
        report = classify_discovery(g, s, usb, (media,), LabCounterSample(g, 91, 3000))
        self.assertEqual(report.frame_dimensions.value, (1280, 720))
        self.assertEqual(report.declared_fps.value, 30)
        self.assertEqual(report.lab_counter_rate.value, Fraction(91, 3))
        self.assertIs(report.audio_modes.origin, Origin.MEDIA_FIXTURE)
        self.assert_no_hardware_claim(report)

    def test_shape_matrix_with_independent_canvas_and_panel(self):
        for w, h in ((720, 1280), (1280, 720), (600, 600), (3200, 900), (1366, 768)):
            s, g = self.attach(w, h)
            canvas = Size(1000, 1800)
            center = Rect(0, 300, 1000, 1200)
            e = Evidence(canvas, (center,), (Rect(0, 0, 1000, 300),
                         Rect(0, 1500, 1000, 300)), g, 1, physical_panel=Size(2000, 3600),
                         reservations_known=True)
            report = classify_discovery(g, s)
            area = classify_area(g, 1, e)
            factor = gcd(w, h)
            self.assertEqual(report.frame_ratio.value, (w//factor, h//factor))
            self.assertIs(report.frame_orientation.value, Orientation.SQUARE if w == h
                          else Orientation.LANDSCAPE if w > h else Orientation.PORTRAIT)
            self.assertEqual(area.candidate_rectangles.value, (center,))
            self.assertFalse(area.full_canvas_candidate.value)
            self.assertIsNone(area.physical_screen_permission.value)
            self.assert_no_hardware_claim(report)

    def test_fragmented_handshake_never_creates_premature_evidence(self):
        s = Session()
        g = s.attach(0)
        fixture = MediaFixture(g, audio=(AudioMode(48000, 2, AudioFormat.PCM16),))
        for i, b in enumerate(V):
            s.receive(g, i+1, bytes([b]))
            report = classify_discovery(g, s, reports=(fixture,))
            self.assertIsNone(report.frame_dimensions.value)
            self.assertIsNone(report.audio_modes.value)
        s.authorization_outcome(g, 20, granted=True)
        data = capability(720, 1280, 30)
        for i, b in enumerate(data[:-1]):
            s.receive(g, 21+i, bytes([b]))
            self.assertIsNone(classify_discovery(g, s, reports=(fixture,)).frame_dimensions.value)
        s.receive(g, 21+len(data)-1, data[-1:])
        self.assertEqual(classify_discovery(g, s).frame_dimensions.value, (720, 1280))
        self.assertIs(s.state, State.READY)

    def test_conflicting_domains_do_not_promote_other_evidence(self):
        s, g = self.attach()
        mode = AudioMode(48000, 2, AudioFormat.PCM16)
        snapshots = UsbSnapshot(g, ScanScope.ACCESSORY, (UsbRecord("a"), UsbRecord("a", Permission.GRANTED)))
        reports = (MediaFixture(g, audio=(mode,)), MediaFixture(g, audio=()))
        for order in itertools.permutations(reports):
            result = classify_discovery(g, s, snapshots, order)
            self.assertIs(result.usb_candidate.status, Status.CONFLICT)
            self.assertIs(result.audio_modes.status, Status.CONFLICT)
            self.assertIsNone(result.audio_modes.value)
            self.assertEqual(result.frame_dimensions.value, (1280, 720))
            self.assert_no_hardware_claim(result)
        identity = resolve_identity(g, (Observation(g, Source.SCREEN_DESCRIPTOR, "a"),
                                       Observation(g, Source.SCREEN_DESCRIPTOR, "b")))
        self.assertIs(identity.resolution, Resolution.CONFLICT)
        self.assertEqual(identity.screen_candidates, ())

    def test_usb_state_matrix_never_certifies_projection(self):
        s, g = self.attach()
        for scope, records in itertools.product(ScanScope, (None, (), (UsbRecord("a"),),
                (UsbRecord("a"), UsbRecord("b")), (UsbRecord("a"), UsbRecord("a", Permission.GRANTED)))):
            snapshot = UsbSnapshot(g, scope, records)
            discovery = analyze_discovery(g, s, snapshot)
            report = classify_discovery(g, s, snapshot)
            self.assertEqual(discovery.identity.screen_candidates, ())
            if discovery.usb.state is not ScanState.CANDIDATE or scope is ScanScope.HOST:
                self.assertEqual(discovery.identity.endpoint_candidates, ())
            self.assert_no_hardware_claim(report)

    def test_dynamic_area_revision_revokes_layout_and_rejects_stale_touch(self):
        s, g = self.attach()
        area_owner, layout_owner = AreaOwner(), LayoutOwner()
        self.assertTrue(area_owner.attach(g))
        self.assertTrue(layout_owner.attach(g))
        canvas = Size(1000, 1800)
        full = Rect(0, 0, 1000, 1800)
        center = Rect(0, 300, 1000, 1200)
        first = Evidence(canvas, (full,), (), g, 1, reservations_known=True)
        second = Evidence(canvas, (center,), (Rect(0, 0, 1000, 300),), g, 2, reservations_known=True)
        logical = Size(1280, 720)
        for evidence in (first, second):
            self.assertTrue(area_owner.update(g, evidence.revision, evidence))
            self.assertTrue(layout_owner.update(evidence, logical))
            self.assertIn(layout_owner.layout.viewport, area_owner.current.candidates)
            self.assertTrue(layout_owner.layout.viewport.contains(layout_owner.layout.content))
        self.assertFalse(area_owner.update(g, 1, first))
        self.assertFalse(layout_owner.update(first, logical))
        self.assertIsNone(layout_owner.map_touch(500, 900, g, 1))
        unknown = Evidence(canvas, (full,), (), g, 3, reservations_known=False)
        self.assertTrue(area_owner.update(g, 3, unknown))
        self.assertTrue(layout_owner.update(unknown, logical))
        self.assertIs(area_owner.current.state, AreaState.UNKNOWN)
        self.assertIsNone(layout_owner.layout)
        self.assertIsNone(layout_owner.map_touch(500, 900, g, 3))
        self.assert_no_hardware_claim(classify_discovery(g, s))

    def test_seeded_geometry_area_and_layout_consistency(self):
        rng = random.Random(608)
        for _ in range(500):
            w, h = rng.randint(1, 4096), rng.randint(1, 4096)
            s, g = self.attach(w, h, rng.randint(1, 60))
            frame = analyze_geometry(g, s).declared_frame
            report = classify_discovery(g, s)
            self.assertEqual(frame.aspect_ratio, report.frame_ratio.value)
            cw, ch = rng.randint(2, 128), rng.randint(2, 128)
            top = rng.randrange(1, ch)
            candidate = Rect(0, top, cw, ch-top)
            e = Evidence(Size(cw, ch), (Rect(0, 0, cw, ch), candidate),
                         (Rect(0, 0, cw, top),), g, 1, reservations_known=True)
            area = analyze_area(g, 1, e)
            self.assertEqual(area.candidates, (candidate,))
            layout = plan(e, Size(w, h))
            if layout is not None:
                self.assertEqual(layout.viewport, candidate)
                self.assertTrue(candidate.contains(layout.content))
                self.assertFalse(layout.content.overlaps(e.reserved[0]))
            self.assert_no_hardware_claim(report)

    def test_500_reconnects_do_not_reuse_prior_generation_data(self):
        s = Session()
        area_owner, layout_owner = AreaOwner(), LayoutOwner()
        previous_usb = previous_media = previous_sample = previous_area = None
        for i in range(500):
            t = i*10
            w, h = ((720, 1280) if i % 2 else (1280, 720))
            s, g = self.attach(w, h, session=s, t=t)
            self.assertTrue(area_owner.attach(g))
            self.assertTrue(layout_owner.attach(g))
            self.assertIsNone(area_owner.current)
            self.assertIsNone(layout_owner.layout)
            reports = () if previous_media is None else (previous_media,)
            stale = classify_discovery(g, s, previous_usb, reports, previous_sample)
            self.assertIsNone(stale.usb_candidate.value)
            self.assertIsNone(stale.audio_modes.value)
            self.assertIsNone(stale.lab_counter_rate.value)
            self.assertEqual(stale.frame_dimensions.value, (w, h))
            if previous_area is not None:
                self.assertIs(classify_area(g, 1, previous_area).candidate_rectangles.status, Status.CONFLICT)
                self.assertFalse(area_owner.update(g-1, 2, previous_area))
                self.assertFalse(layout_owner.update(previous_area, Size(w, h)))
            previous_usb = UsbSnapshot(g, ScanScope.ACCESSORY, (UsbRecord("fixture"),))
            previous_media = MediaFixture(g, audio=(AudioMode(48000, 2, AudioFormat.PCM16),))
            previous_sample = LabCounterSample(g, 30, 1000)
            previous_area = Evidence(Size(w, h), (Rect(0, 0, w, h),), (), g, 1, reservations_known=True)
            self.assertTrue(area_owner.update(g, 1, previous_area))
            self.assertTrue(layout_owner.update(previous_area, Size(w, h)))
            s.detach(g, t+4)
            area_owner.detach(g)
            layout_owner.detach(g)
            self.assertIsNone(area_owner.current)
            self.assertIsNone(layout_owner.layout)
            terminal = classify_discovery(g, s, reports=(previous_media,), sample=previous_sample)
            self.assertIsNone(terminal.frame_dimensions.value)
            self.assertIsNone(terminal.audio_modes.value)
            self.assertIsNone(terminal.lab_counter_rate.value)

    def test_terminal_events_require_explicit_cross_owner_retirement(self):
        for event in ("stop", "timeout", "eof", "bad-header"):
            s, g = self.attach()
            owner = AreaOwner()
            owner.attach(g)
            e = Evidence(Size(100, 100), (Rect(0, 0, 100, 100),), (), g, 1, reservations_known=True)
            owner.update(g, 1, e)
            if event == "stop":
                s.receive(g, 4, STOP)
            elif event == "timeout":
                s.tick(g, s.deadline)
            elif event == "eof":
                s.eof(g, 4)
            else:
                s.receive(g, 4, bytes.fromhex("424144210100000000"))
            self.assertIs(analyze_geometry(g, s).state, ProtocolState.TERMINAL)
            self.assertIsNone(classify_discovery(g, s).frame_dimensions.value)
            # Separate owners have no automatic event bridge: retire explicitly.
            self.assertTrue(owner.detach(g))
            self.assertIsNone(owner.current)

    def test_report_is_read_only_and_never_an_authorization_token(self):
        s, g = self.attach()
        before = (s.state, s.now, s.deadline, s.geometry, bytes(s.decoder.buffer))
        for _ in range(100):
            report = classify_discovery(g, s, sample=LabCounterSample(g, 30, 1000))
            self.assert_no_hardware_claim(report)
        self.assertEqual(before, (s.state, s.now, s.deadline, s.geometry, bytes(s.decoder.buffer)))


if __name__ == "__main__":
    unittest.main()
