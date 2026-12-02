"""11.03: raw-frame pressure, age and current ownership regressions."""
import unittest
from dataclasses import replace

from buffered_frame_route import BufferedFrameRoute, MAX_QUEUE_BYTES
from synthetic_frame_source import Decision
from oem_temporary_overlay import OverlayAction, OverlayEvent
from configuration_validation_model import TrialOutcome
from resolution_model import Resolution
from test_auto_configuration_integration_contract import trial
from test_display_orientation_contract import setup

SIZE = 160 * 90 * 3


class FrameBufferTests(unittest.TestCase):
    def setUp(self):
        self.configure()

    def configure(self, **limits):
        _, d, _, _, self.requests, kw = setup(Resolution(160, 90), 0)
        self.route = BufferedFrameRoute(**limits)
        c = self.route.coordinator
        self.assertTrue(self.route.attach(d.capabilities, 900))
        g, r, m = self.route.propose(901)
        self.assertTrue(self.route.reply(g, r, m, 1, 902))
        self.d = replace(d, request_id=r)
        grant = c.n.grant
        self.assertTrue(self.route.observe(grant, (self.d,), 1000))
        p = self.route.assess(self.requests, 1000, "fixture", **kw).configuration
        self.kw = dict(kw, trials=(trial(p, TrialOutcome.PASS, capture_id=self.d.scope.capture_id),))
        self.assertTrue(c.ready(grant, 1000, geometry=True, config=True, keyframe=True, touch=True, audio=True))
        self.ticket = c.media
        self.assertTrue(self.route.authorize_source(Decision.ALLOW_FIXTURE, self.ticket,
            self.d.scope, self.requests, 1000, "fixture", **self.kw))
        attempt = self.call(self.route.prepare_encoder, 1000)
        self.assertIsNotNone(attempt)
        self.assertTrue(self.route.acknowledge_fixture(attempt, True, self.ticket, self.requests,
                                                      1001, "fixture", **self.kw))

    def call(self, method, now, **changes):
        return method(self.ticket, self.requests, now, "fixture", **dict(self.kw, **changes))

    def open(self):
        return self.call(self.route.open_buffer, 1001)

    def put(self, now=1002, **changes):
        return self.call(self.route.produce, now, **changes)

    def take(self, now=1003, **changes):
        return self.call(self.route.consume, now, **changes)

    def test_requires_explicit_open(self):
        self.assertFalse(self.put())
        self.assertIsNone(self.take())

    def test_fifo_and_exact_bytes(self):
        self.assertTrue(self.open())
        self.assertTrue(self.put())
        self.assertTrue(self.put(1003))
        self.assertEqual(self.route.stats.queued_bytes, 2*SIZE)
        self.assertEqual(self.take(1004).frame.sequence, 1)
        self.assertEqual(self.take(1004).frame.sequence, 2)
        self.assertEqual(self.route.stats.queued_bytes, 0)
        self.assertIsNone(self.take(1004))

    def test_frame_pressure_drops_oldest(self):
        self.configure(max_frames=2)
        self.assertTrue(self.open())
        for now in range(1002, 1007):
            self.assertTrue(self.put(now))
        self.assertEqual(self.route.stats.dropped_pressure, 3)
        self.assertEqual(self.route.stats.queued_frames, 2)
        self.assertEqual(self.take(1007).frame.sequence, 4)

    def test_byte_pressure_independent_of_count(self):
        self.configure(max_frames=8, max_bytes=SIZE*2-1)
        self.assertTrue(self.open())
        self.assertTrue(self.put())
        self.assertTrue(self.put(1003))
        self.assertEqual(self.route.stats.queued_bytes, SIZE)
        self.assertEqual(self.route.stats.dropped_pressure, 1)
        self.assertEqual(self.take(1004).frame.sequence, 2)

    def test_too_small_buffer_refuses_open(self):
        self.configure(max_bytes=SIZE-1)
        self.assertFalse(self.open())
        self.assertFalse(self.put())

    def test_age_exact_boundary_and_expiry(self):
        self.configure(max_age_ms=2)
        self.assertTrue(self.open())
        self.assertTrue(self.put())
        self.assertTrue(self.put(1003))
        self.assertEqual(self.take(1004).frame.sequence, 1)
        self.assertIsNone(self.take(1006))
        self.assertEqual(self.route.stats.dropped_expired, 1)
        self.assertEqual(self.route.stats.queued_bytes, 0)

    def test_expiry_pruned_before_produce(self):
        self.configure(max_frames=1, max_age_ms=1)
        self.assertTrue(self.open())
        self.assertTrue(self.put())
        self.assertTrue(self.put(1005))
        self.assertEqual(self.route.stats.dropped_expired, 1)
        self.assertEqual(self.route.stats.dropped_pressure, 0)

    def test_oem_preemption_flushes_on_next_operation(self):
        self.assertTrue(self.open())
        self.assertTrue(self.put())
        self.assertTrue(self.route.receive_overlay(OverlayEvent(1,"menu",1,OverlayAction.OPEN),1003))
        self.assertIsNone(self.take(1004))
        self.assertEqual(self.route.stats.queued_bytes, 0)

    def test_source_revocation_blocks_queued_frame(self):
        self.assertTrue(self.open())
        self.assertTrue(self.put())
        self.route.revoke_source()
        self.assertIsNone(self.take())
        self.assertEqual(self.route.stats.queued_frames, 0)

    def test_detach_blocks_queued_frame(self):
        self.assertTrue(self.open())
        self.assertTrue(self.put())
        self.assertTrue(self.route.detach(1,1003))
        self.assertIsNone(self.take(1004))
        self.assertEqual(self.route.stats.queued_bytes, 0)

    def test_out_of_band_encoder_input_invalidates_queue(self):
        self.assertTrue(self.open())
        self.assertTrue(self.put())
        self.assertIsNotNone(self.call(self.route.next_encoder_input,1003))
        self.assertIsNone(self.take(1004))
        self.assertEqual(self.route.stats.queued_bytes, 0)

    def test_clock_regression_cannot_revive(self):
        self.assertTrue(self.open())
        self.assertTrue(self.put(1004))
        self.assertIsNone(self.take(1003))
        self.assertIsNone(self.take(1005))

    def test_missing_current_evidence_closes_queue(self):
        self.assertTrue(self.open())
        self.assertTrue(self.put())
        self.assertIsNone(self.take(resource_samples=()))
        self.assertEqual(self.route.stats.queued_bytes,0)
        self.assertFalse(self.put(1004))

    def test_duplicate_produce_time_fails_closed(self):
        self.assertTrue(self.open())
        self.assertTrue(self.put())
        self.assertFalse(self.put())
        self.assertEqual(self.route.stats.queued_frames,0)

    def test_explicit_close_and_reopen_counters(self):
        self.configure(max_frames=1)
        self.assertTrue(self.open())
        self.assertTrue(self.put())
        self.assertTrue(self.put(1003))
        self.assertEqual(self.route.stats.dropped_pressure,1)
        self.route.close_buffer()
        self.assertEqual(self.route.stats.queued_bytes,0)
        self.assertTrue(self.call(self.route.open_buffer,1004))
        self.assertEqual(self.route.stats.dropped_pressure,0)

    def test_invalid_limits(self):
        for kw in (dict(max_frames=0),dict(max_frames=9),dict(max_bytes=MAX_QUEUE_BYTES+1),
                   dict(max_age_ms=0),dict(max_age_ms=True),dict(max_bytes=-1)):
            with self.subTest(kw=kw), self.assertRaises(ValueError):
                BufferedFrameRoute(**kw)
