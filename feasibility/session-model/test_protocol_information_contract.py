"""06.03 acceptance: synthetic protocol evidence is not physical display evidence."""
import itertools
import unittest

from protocol_information_model import (
    DeclaredVideo, ProtocolState, analyze_discovery, analyze_protocol,
)
from screen_identity_model import Resolution, Source
from session_model import Session, State
from usb_information_model import Permission, ScanScope, ScanState, UsbRecord, UsbSnapshot

VERSION = bytes.fromhex("444c533101000000020100")
CAPABILITY = bytes.fromhex("444c53310200000006050002d0001e")
READY = bytes.fromhex("444c53310300000000")
STOP = bytes.fromhex("444c53310500000000")


class ProtocolInformationContractTests(unittest.TestCase):
    def ready(self, s=None, start=0, geometry=CAPABILITY):
        if s is None:
            s = Session()
        g = s.attach(start)
        s.receive(g, start + 1, VERSION)
        s.authorization_outcome(g, start + 2, granted=True)
        s.receive(g, start + 3, geometry)
        self.assertIs(s.state, State.READY)
        return s, g

    def assert_unknown_hardware(self, report):
        for field in ("physical_screen_size", "permitted_viewport", "measured_fps",
                      "audio_capabilities", "touch_capabilities", "screen_identity"):
            self.assertIsNone(getattr(report, field))

    def test_absent_and_mismatched_session_information(self):
        report = analyze_protocol(1, None)
        self.assertIs(report.state, ProtocolState.UNKNOWN)
        self.assertIsNone(report.accepted_version)
        self.assert_unknown_hardware(report)
        s, g = self.ready()
        for generation in (g + 1, g + 2):
            report = analyze_protocol(generation, s)
            self.assertTrue(report.ignored_generation)
            self.assertIs(report.state, ProtocolState.UNKNOWN)
            self.assertIsNone(report.session_state)
            self.assertIsNone(report.declared_video)

    def test_pending_stages_do_not_fabricate_capabilities(self):
        s = Session()
        g = s.attach(0)
        for state, version in ((State.VERSION, None),
                               (State.AUTHORIZATION_PENDING, (1, 0)),
                               (State.CAPABILITY, (1, 0))):
            report = analyze_protocol(g, s)
            self.assertIs(report.state, ProtocolState.PENDING)
            self.assertIs(report.session_state, state)
            self.assertEqual(report.accepted_version, version)
            self.assertIsNone(report.declared_video)
            self.assert_unknown_hardware(report)
            if state is State.VERSION:
                s.receive(g, 1, VERSION)
            elif state is State.AUTHORIZATION_PENDING:
                s.authorization_outcome(g, 2, granted=True)

    def test_declared_geometry_is_not_physical_or_measured(self):
        s, g = self.ready()
        for state in (State.READY, State.ACTIVE):
            report = analyze_protocol(g, s)
            self.assertIs(report.state, ProtocolState.DECLARED)
            self.assertIs(report.session_state, state)
            self.assertEqual(report.accepted_version, (1, 0))
            self.assertEqual(report.declared_video, DeclaredVideo(1280, 720, 30))
            self.assertEqual(report.source, "synthetic-dls1")
            self.assert_unknown_hardware(report)
            if state is State.READY:
                s.receive(g, 4, READY)

    def test_portrait_landscape_square_and_boundary_values_preserved(self):
        for w, h, fps in itertools.product((1, 720, 1280, 4096),
                                           (1, 720, 1280, 4096), (1, 30, 60)):
            payload = b"".join(v.to_bytes(2, "big") for v in (w, h, fps))
            packet = bytes.fromhex("444c53310200000006") + payload
            s, g = self.ready(geometry=packet)
            self.assertEqual(analyze_protocol(g, s).declared_video,
                             DeclaredVideo(w, h, fps))

    def test_terminal_events_remove_current_declarations(self):
        for event in ("stop", "detach", "timeout", "eof", "malformed"):
            s, g = self.ready()
            s.receive(g, 4, READY)
            if event == "stop":
                s.receive(g, 5, STOP)
            elif event == "detach":
                s.detach(g, 5)
            elif event == "timeout":
                s.tick(g, s.deadline)
            elif event == "eof":
                s.eof(g, 5)
            else:
                s.receive(g, 5, bytes.fromhex("424144210100000000"))
            report = analyze_protocol(g, s)
            self.assertIs(report.state, ProtocolState.TERMINAL)
            self.assertIsNone(report.declared_video)
            self.assertIsNone(report.accepted_version)
            self.assert_unknown_hardware(report)

    def test_corrupt_fixture_state_fails_closed(self):
        for geometry in (None, [1280, 720, 30], (1280, 720), (0, 720, 30),
                         (1280, 4097, 30), (1280, 720, 61), (True, 720, 30),
                         (1280.0, 720, 30)):
            s, g = self.ready()
            s.geometry = geometry
            report = analyze_protocol(g, s)
            self.assertIs(report.state, ProtocolState.INCONSISTENT)
            self.assertIsNone(report.declared_video)
        s = Session()
        g = s.attach(0)
        s.geometry = (1280, 720, 30)
        self.assertIs(analyze_protocol(g, s).state, ProtocolState.INCONSISTENT)
        s.geometry = None
        s.state = "ACTIVE"
        self.assertIs(analyze_protocol(g, s).state, ProtocolState.INCONSISTENT)
        s.state = State.VERSION
        s.generation = True
        self.assertIs(analyze_protocol(g, s).state, ProtocolState.INCONSISTENT)

    def test_analysis_is_read_only_and_snapshot_requires_refresh(self):
        s, g = self.ready()
        before = (s.state, s.now, s.deadline, s.geometry, s.decoder, bytes(s.decoder.buffer))
        first = analyze_protocol(g, s)
        self.assertEqual(first, analyze_protocol(g, s))
        self.assertEqual(before, (s.state, s.now, s.deadline, s.geometry,
                                  s.decoder, bytes(s.decoder.buffer)))
        s.detach(g, 4)
        self.assertIs(first.state, ProtocolState.DECLARED)
        self.assertIs(analyze_protocol(g, s).state, ProtocolState.TERMINAL)
        new = s.attach(5)
        self.assertIs(analyze_protocol(g, s).state, ProtocolState.UNKNOWN)
        self.assertIsNone(analyze_protocol(new, s).declared_video)

    def test_usb_and_protocol_do_not_establish_endpoint_binding_or_screen_identity(self):
        s, g = self.ready()
        for permission in Permission:
            snap = UsbSnapshot(g, ScanScope.ACCESSORY, (UsbRecord("a", permission),))
            report = analyze_discovery(g, s, snap)
            self.assertIs(report.protocol.state, ProtocolState.DECLARED)
            self.assertIs(report.usb.state, ScanState.CANDIDATE)
            self.assertIs(report.identity.resolution, Resolution.UNKNOWN)
            self.assertEqual(report.identity.endpoint_candidates, ((Source.USB_ACCESSORY, "a"),))
            self.assertEqual(report.identity.screen_candidates, ())
            self.assertFalse(report.endpoint_binding_verified)

    def test_ambiguous_conflicting_host_or_stale_usb_does_not_create_identity(self):
        s, g = self.ready()
        for snap in (None, UsbSnapshot(g, ScanScope.ACCESSORY, ()),
                     UsbSnapshot(g, ScanScope.ACCESSORY, (UsbRecord("a"), UsbRecord("b"))),
                     UsbSnapshot(g, ScanScope.ACCESSORY,
                                 (UsbRecord("a"), UsbRecord("a", Permission.GRANTED))),
                     UsbSnapshot(g, ScanScope.HOST, (UsbRecord("a"),)),
                     UsbSnapshot(g + 1, ScanScope.ACCESSORY, (UsbRecord("a"),))):
            report = analyze_discovery(g, s, snap)
            self.assertEqual(report.identity.endpoint_candidates, ())
            self.assertEqual(report.identity.screen_candidates, ())
            self.assertIs(report.identity.resolution, Resolution.UNKNOWN)
            self.assertFalse(report.endpoint_binding_verified)
            self.assertIs(report.protocol.state, ProtocolState.DECLARED)

    def test_invalid_arguments_and_declared_field_boundaries(self):
        for invalid in (None, True, 0, -1, 1 << 63, "1"):
            with self.assertRaises(ValueError):
                analyze_protocol(invalid, None)
            with self.assertRaises(ValueError):
                analyze_discovery(invalid, None, None)
        for invalid in ({}, object(), "DLS1"):
            with self.assertRaises(ValueError):
                analyze_protocol(1, invalid)
        for triple in ((0, 1, 1), (1, 4097, 1), (1, 1, 61), (True, 1, 1)):
            with self.assertRaises(ValueError):
                DeclaredVideo(*triple)


if __name__ == "__main__":
    unittest.main()
