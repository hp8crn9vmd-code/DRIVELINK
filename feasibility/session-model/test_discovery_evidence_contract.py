"""06.07 classification acceptance: never promote fixture values to hardware facts."""
import itertools
import unittest
from fractions import Fraction

from discovery_evidence_model import (
    Classification, LabCounterSample, Origin, Status, classify_discovery,
)
from media_capability_model import AudioFormat, AudioMode, MediaFixture
from screen_geometry_model import Orientation
from session_model import Session
from usb_information_model import ScanScope, UsbRecord, UsbSnapshot

V = bytes.fromhex("444c533101000000020100")
C = bytes.fromhex("444c53310200000006050002d0001e")
R = bytes.fromhex("444c53310300000000")


class DiscoveryEvidenceTests(unittest.TestCase):
    def active(self):
        s = Session()
        g = s.attach(0)
        s.receive(g, 1, V)
        s.authorization_outcome(g, 2, granted=True)
        s.receive(g, 3, C + R)
        return s, g

    def assert_unknown(self, evidence):
        self.assertIs(evidence.classification, Classification.UNKNOWN)
        self.assertIs(evidence.status, Status.UNAVAILABLE)
        self.assertIs(evidence.origin, Origin.NONE)
        self.assertIsNone(evidence.value)

    def test_missing_evidence_stays_unknown(self):
        report = classify_discovery(1, None)
        for name, value in vars(report).items():
            if name not in ("generation", "lab_counter_sample"):
                self.assert_unknown(value)
        self.assertIsNone(report.lab_counter_sample)

    def test_declared_frame_and_inferred_shape_have_distinct_origins(self):
        s, g = self.active()
        r = classify_discovery(g, s)
        self.assertEqual(r.frame_dimensions.value, (1280, 720))
        self.assertIs(r.frame_dimensions.classification, Classification.DECLARED)
        self.assertIs(r.frame_dimensions.origin, Origin.DLS1)
        self.assertEqual(r.frame_dimensions.unit, "pixels")
        self.assertEqual(r.declared_fps.value, 30)
        self.assertIs(r.declared_fps.classification, Classification.DECLARED)
        self.assertEqual(r.frame_ratio.value, (16, 9))
        self.assertIs(r.frame_orientation.value, Orientation.LANDSCAPE)
        for field in (r.frame_orientation, r.frame_ratio):
            self.assertIs(field.classification, Classification.INFERRED)
            self.assertIs(field.origin, Origin.FRAME_DERIVATION)
        self.assertEqual(r.protocol_version.value, (1, 0))
        self.assertIs(r.protocol_version.classification, Classification.INFERRED)

    def test_synthetic_measurement_preserves_exact_sample_and_never_display_fps(self):
        s, g = self.active()
        sample = LabCounterSample(g, 91, 3000)
        r = classify_discovery(g, s, sample=sample)
        self.assertEqual(r.lab_counter_rate.value, Fraction(91, 3))
        self.assertIs(r.lab_counter_rate.classification, Classification.MEASURED)
        self.assertIs(r.lab_counter_rate.origin, Origin.LAB_COUNTER)
        self.assertEqual(r.lab_counter_rate.unit, "frames/s")
        self.assertEqual(r.lab_counter_sample, sample)
        self.assertEqual(r.declared_fps.value, 30)
        self.assert_unknown(r.actual_display_fps)

    def test_zero_sample_is_present_not_missing(self):
        s, g = self.active()
        r = classify_discovery(g, s, sample=LabCounterSample(g, 0, 1000))
        self.assertIs(r.lab_counter_rate.status, Status.PRESENT)
        self.assertEqual(r.lab_counter_rate.value, 0)
        self.assert_unknown(r.actual_display_fps)

    def test_usb_fixture_counts_are_not_identity_or_measurements(self):
        s, g = self.active()
        for count in (0, 1, 2):
            records = tuple(UsbRecord(str(i)) for i in range(count))
            r = classify_discovery(g, s, UsbSnapshot(g, ScanScope.ACCESSORY, records))
            self.assertEqual(r.usb_count.value, count)
            self.assertIs(r.usb_count.classification, Classification.INFERRED)
            self.assertIs(r.usb_count.origin, Origin.USB_FIXTURE)
            self.assert_unknown(r.physical_screen_identity)
            self.assertFalse(r.endpoint_binding_verified)
            if count == 0:
                self.assertIs(r.usb_candidate.status, Status.EMPTY)
            elif count == 1:
                self.assertIs(r.usb_candidate.value, True)
            else:
                self.assert_unknown(r.usb_candidate)

    def test_conflicts_and_empty_declarations_remain_distinct(self):
        s, g = self.active()
        mode = AudioMode(48000, 2, AudioFormat.PCM16)
        records = (MediaFixture(g, audio=(mode,)), MediaFixture(g, audio=()))
        for order in itertools.permutations(records):
            r = classify_discovery(g, s, reports=order)
            self.assertIs(r.audio_modes.classification, Classification.DECLARED)
            self.assertIs(r.audio_modes.status, Status.CONFLICT)
            self.assertIsNone(r.audio_modes.value)
            self.assertIs(r.audio_modes.origin, Origin.MEDIA_FIXTURE)
            self.assert_unknown(r.touch_modes)
        r = classify_discovery(g, s, reports=(records[1],))
        self.assertIs(r.audio_modes.status, Status.EMPTY)
        self.assertEqual(r.audio_modes.value, frozenset())
        r = classify_discovery(g, s, reports=(records[0],))
        self.assertIs(r.audio_modes.status, Status.PRESENT)
        self.assertEqual(r.audio_modes.value, frozenset((mode,)))

    def test_corrupt_protocol_and_conflicting_usb_cannot_produce_values(self):
        s, g = self.active()
        s.geometry = (0, 720, 30)
        snap = UsbSnapshot(g, ScanScope.ACCESSORY,
                           (UsbRecord("a"), UsbRecord("a", manufacturer="other")))
        r = classify_discovery(g, s, snap, sample=LabCounterSample(g, 30, 1000))
        for field in (r.frame_dimensions, r.declared_fps, r.usb_count, r.usb_candidate):
            self.assertIs(field.status, Status.CONFLICT)
            self.assertIsNone(field.value)
        self.assert_unknown(r.frame_ratio)
        self.assert_unknown(r.lab_counter_rate)

    def test_terminal_and_stale_measurements_are_suppressed(self):
        s, g = self.active()
        sample = LabCounterSample(g, 30, 1000)
        self.assert_unknown(classify_discovery(g, s,
                            sample=LabCounterSample(g+1, 30, 1000)).lab_counter_rate)
        s.detach(g, 4)
        r = classify_discovery(g, s, sample=sample)
        self.assert_unknown(r.lab_counter_rate)
        self.assertIsNone(r.lab_counter_sample)
        self.assert_unknown(r.frame_dimensions)
        new = s.attach(5)
        self.assert_unknown(classify_discovery(new, s, sample=sample).lab_counter_rate)
        self.assert_unknown(classify_discovery(g, s, sample=sample).declared_fps)

    def test_sample_bounds_and_strict_types(self):
        for frames in (-1, 1_000_001, True, 1.0, "1"):
            with self.assertRaises(ValueError):
                LabCounterSample(1, frames, 1000)
        for elapsed in (0, -1, 3_600_001, True, 1.0, "1"):
            with self.assertRaises(ValueError):
                LabCounterSample(1, 1, elapsed)
        with self.assertRaises(ValueError):
            LabCounterSample(True, 1, 1)
        with self.assertRaises(ValueError):
            classify_discovery(1, None, sample={})

    def test_full_fixture_report_never_establishes_hardware_or_activation(self):
        s, g = self.active()
        before = (s.now, s.deadline, s.state, s.geometry)
        snap = UsbSnapshot(g, ScanScope.ACCESSORY, (UsbRecord("private-token"),))
        r = classify_discovery(g, s, snap,
              (MediaFixture(g, audio=(AudioMode(48000, 2, AudioFormat.PCM16),)),),
              LabCounterSample(g, 30, 1000))
        for field in (r.physical_screen_size, r.physical_screen_identity,
                      r.physical_orientation, r.actual_display_fps, r.permitted_viewport):
            self.assert_unknown(field)
        self.assertFalse(r.activation_authorized)
        self.assertFalse(r.endpoint_binding_verified)
        self.assertNotIn("private-token", repr(r))
        self.assertEqual(before, (s.now, s.deadline, s.state, s.geometry))


if __name__ == "__main__":
    unittest.main()
