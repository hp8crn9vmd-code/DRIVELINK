"""11.02: validate only fixture encoder lifecycle, not encoded output."""
import unittest
from dataclasses import replace

from hardware_encoder_route import HardwareEncoderRoute
from synthetic_frame_source import Decision
from oem_temporary_overlay import OverlayAction, OverlayEvent
from configuration_validation_model import TrialOutcome
from video_codec_model import CodecSnapshot, Implementation
from resolution_model import Resolution
from test_auto_configuration_integration_contract import trial
from test_display_orientation_contract import setup


class HardwareEncoderTests(unittest.TestCase):
    def setUp(self):
        self.setup_route()

    def setup_route(self, software=False):
        _, d, _, _, self.requests, kw = setup(Resolution(160, 90), 0)
        if software:
            kw["codecs"] = CodecSnapshot(1, tuple(replace(r, hardware=False, software_only=True)
                                                   for r in kw["codecs"].records))
        self.route = HardwareEncoderRoute()
        c = self.route.coordinator
        self.assertTrue(self.route.attach(d.capabilities, 900))
        g, r, m = self.route.propose(901)
        self.assertTrue(self.route.reply(g, r, m, 1, 902))
        self.d = replace(d, request_id=r)
        grant = c.n.grant
        self.assertTrue(self.route.observe(grant, (self.d,), 1000))
        plan = self.route.assess(self.requests, 1000, "fixture", **kw).configuration
        self.kw = dict(kw, trials=(trial(plan, TrialOutcome.PASS,
                                        capture_id=self.d.scope.capture_id),))
        self.assertTrue(c.ready(grant, 1000, geometry=True, config=True,
                                keyframe=True, touch=True, audio=True))
        self.ticket = c.media
        self.assertTrue(self.route.authorize_source(Decision.ALLOW_FIXTURE, self.ticket,
            self.d.scope, self.requests, 1000, "fixture", **self.kw))

    def prepare(self, now=1000, **changes):
        return self.route.prepare_encoder(self.ticket, self.requests, now, "fixture",
                                          **dict(self.kw, **changes))

    def acknowledge(self, attempt, success=True, now=1001, **changes):
        return self.route.acknowledge_fixture(attempt, success, self.ticket,
            self.requests, now, "fixture", **dict(self.kw, **changes))

    def next_input(self, now=1002, **changes):
        return self.route.next_encoder_input(self.ticket, self.requests, now, "fixture",
                                             **dict(self.kw, **changes))

    def ready(self):
        a = self.prepare()
        self.assertIsNotNone(a)
        self.assertTrue(self.acknowledge(a))
        return a

    def test_exact_hardware_plan_and_fixture_inputs(self):
        a = self.ready()
        self.assertIs(a.plan.implementation, Implementation.HARDWARE)
        self.assertEqual(a.plan.encoder, "video/avc")
        first = self.next_input()
        second = self.next_input(1003)
        self.assertIs(first.attempt, a)
        self.assertEqual(first.frame.sequence, 1)
        self.assertEqual(second.frame.sequence, 2)
        self.assertEqual(len(first.frame.rgb24), 160*90*3)
        self.assertIsNone(first.encoded_bytes)
        self.assertFalse(first.hardware_verified)
        self.assertFalse(self.route.physical_encoding_verified)

    def test_no_initialization_ack_no_input(self):
        self.assertIsNotNone(self.prepare())
        self.assertIsNone(self.next_input())

    def test_software_plan_cannot_open_hardware_route(self):
        self.setup_route(software=True)
        self.assertIsNone(self.prepare())
        self.assertIsNone(self.next_input())

    def test_missing_codec_evidence(self):
        self.assertIsNone(self.prepare(codecs=None))

    def test_equal_attempt_is_not_owned(self):
        a = self.prepare()
        self.assertFalse(self.acknowledge(replace(a)))
        self.assertFalse(self.acknowledge(a))

    def test_failed_ack_requires_fresh_attempt(self):
        a = self.prepare()
        self.assertFalse(self.acknowledge(a, False))
        self.assertFalse(self.acknowledge(a))
        self.assertIsNone(self.next_input())

    def test_ack_replay_stops_encoder(self):
        a = self.ready()
        self.assertFalse(self.acknowledge(a))
        self.assertIsNone(self.next_input())

    def test_stale_ack_rejected(self):
        a = self.prepare(1001)
        self.assertFalse(self.acknowledge(a, now=1000))

    def test_revoked_source_blocks_input(self):
        self.ready()
        self.route.revoke_source()
        self.assertIsNone(self.next_input())

    def test_reauthorization_invalidates_encoder(self):
        self.ready()
        self.assertTrue(self.route.authorize_source(Decision.ALLOW_FIXTURE, self.ticket,
            self.d.scope, self.requests, 1001, "fixture", **self.kw))
        self.assertIsNone(self.next_input())

    def test_oem_interrupt_blocks_input(self):
        self.ready()
        self.assertTrue(self.route.receive_overlay(OverlayEvent(1,"menu",1,OverlayAction.OPEN),1002))
        self.assertIsNone(self.next_input(1003))

    def test_changed_evidence_closes_encoder(self):
        self.ready()
        self.assertIsNone(self.next_input(resource_samples=()))
        self.assertIsNone(self.next_input(1003))

    def test_stale_input_clock_closes_encoder(self):
        self.ready()
        self.assertIsNone(self.next_input(1000))
        self.assertIsNone(self.next_input(1003))

    def test_external_frame_consumption_invalidates_binding(self):
        self.ready()
        self.assertIsNotNone(self.route.frame(self.ticket, self.requests, 1002,
                                               "fixture", **self.kw))
        self.assertIsNone(self.next_input(1003))

    def test_explicit_stop(self):
        self.ready()
        self.route.stop_encoder()
        self.assertIsNone(self.next_input())
