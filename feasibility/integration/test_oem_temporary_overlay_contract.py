"""10.07: OEM priority and conditional shared-route recovery."""
import unittest
from dataclasses import replace

from oem_temporary_overlay import OEMTemporaryOverlayRoute, OverlayAction, OverlayEvent
from coordinator import MAX_BLOCKERS
from configuration_validation_model import TrialOutcome
from display_pipeline_model import PipelineState
from negotiation import Mode, Support
from resolution_model import Resolution
from test_auto_configuration_integration_contract import trial
from test_display_orientation_contract import setup


class OEMTemporaryOverlayTests(unittest.TestCase):
    def setUp(self):
        _, self.d, _, _, self.requests, self.kw = setup(Resolution(160, 90), 0)
        self.route = OEMTemporaryOverlayRoute()
        self.c = self.route.coordinator
        self.report = self.d.capabilities
        self.assertTrue(self.route.attach(self.report, 900))

    def event(self, action, token="menu", event_id=1, now=1001, generation=1):
        return self.route.receive_overlay(OverlayEvent(generation, token, event_id, action), now)

    def ready(self):
        g, r, m = self.route.propose(901)
        self.assertIs(m, Mode.SHARED)
        self.assertTrue(self.route.reply(g, r, m, 1, 902))
        grant = self.c.n.grant
        d = replace(self.d, request_id=r)
        self.assertTrue(self.route.observe(grant, (d,), 1000))
        plan = self.route.assess(self.requests, 1000, "fixture", **self.kw).configuration
        passed = trial(plan, TrialOutcome.PASS, capture_id=d.scope.capture_id)
        self.assertTrue(self.c.ready(grant, 1000, geometry=True, config=True,
                                     keyframe=True, touch=True, audio=True))
        self.assertIs(self.route.assess(self.requests, 1000, "fixture",
                                      **dict(self.kw, trials=(passed,))).state, PipelineState.READY)
        return grant, d, self.c.media, passed

    def test_unknown_support_still_respects_preemption(self):
        self.assertIs(self.route.overlay_support, Support.UNKNOWN)
        self.assertTrue(self.event(OverlayAction.OPEN))
        self.assertIsNone(self.route.advance(1002))
        self.assertFalse(self.route.physical_overlay_verified)

    def test_open_revokes_ticket_and_cancels_touch(self):
        _, _, ticket, _ = self.ready()
        self.assertTrue(self.c.begin_touch(ticket))
        self.assertTrue(self.event(OverlayAction.OPEN))
        self.assertFalse(self.c.allowed(ticket))
        self.assertEqual(self.c.cancelled, 1)
        self.assertFalse(self.c.end_touch(ticket))
        self.assertIs(self.route.assess(self.requests, 1002, "fixture", **self.kw).state,
                      PipelineState.BLOCKED)

    def test_pending_request_rejected_during_overlay(self):
        g, r, m = self.route.propose(901)
        self.assertTrue(self.event(OverlayAction.OPEN, now=902))
        self.assertFalse(self.route.reply(g, r, m, 1, 903))

    def test_nested_menus_require_all_matching_closes(self):
        self.assertTrue(self.event(OverlayAction.OPEN))
        self.assertTrue(self.event(OverlayAction.OPEN, "camera", 2, 1002))
        self.assertTrue(self.event(OverlayAction.CLOSE, now=1003))
        self.assertIsNone(self.route.advance(1004))
        self.assertTrue(self.event(OverlayAction.CLOSE, "camera", 2, 1005))
        self.assertIs(self.route.advance(1006)[2], Mode.SHARED)

    def test_wrong_close_and_duplicate_open_cannot_release(self):
        self.assertTrue(self.event(OverlayAction.OPEN))
        self.assertFalse(self.event(OverlayAction.OPEN, now=1002))
        self.assertFalse(self.event(OverlayAction.CLOSE, event_id=2, now=1003))
        self.assertFalse(self.event(OverlayAction.CLOSE, token="other", now=1004))
        self.assertIsNone(self.route.advance(1005))

    def test_stale_generation_and_timestamp_rejected(self):
        self.assertTrue(self.event(OverlayAction.OPEN))
        self.assertFalse(self.event(OverlayAction.CLOSE, generation=2, now=1002))
        self.assertFalse(self.event(OverlayAction.CLOSE, now=1000))
        self.assertIsNone(self.route.advance(1003))

    def test_release_requires_fresh_request_and_observation(self):
        grant, d, ticket, _ = self.ready()
        self.assertTrue(self.event(OverlayAction.OPEN))
        self.assertTrue(self.event(OverlayAction.CLOSE, now=1002))
        new = self.route.advance(1003)
        self.assertIs(new[2], Mode.SHARED)
        self.assertNotEqual(new[1], grant.request)
        self.assertFalse(self.route.observe(grant, (d,), 1004))
        self.assertFalse(self.c.allowed(ticket))
        self.assertIs(self.route.assess(self.requests, 1004, "fixture", **self.kw).state,
                      PipelineState.BLOCKED)

    def test_checkpoint_is_not_authority_to_resume(self):
        _, _, ticket, passed = self.ready()
        self.assertTrue(self.c.save(ticket, "maps"))
        self.assertEqual(self.route.resume_checkpoint(ticket, self.requests, 1000,
                         "fixture", **dict(self.kw, trials=(passed,))).screen, "maps")
        self.assertTrue(self.event(OverlayAction.OPEN))
        self.assertIsNone(self.route.resume_checkpoint(ticket, self.requests, 1002,
                          "fixture", **dict(self.kw, trials=(passed,))))
        self.assertTrue(self.event(OverlayAction.CLOSE, now=1003))
        self.assertIsNone(self.route.resume_checkpoint(ticket, self.requests, 1004,
                          "fixture", **dict(self.kw, trials=(passed,))))

    def test_overflow_blocks_until_reconnect(self):
        for i in range(1, MAX_BLOCKERS + 2):
            self.assertTrue(self.event(OverlayAction.OPEN, str(i), i, 1000+i))
        self.assertTrue(self.c.overflow)
        for i in range(1, MAX_BLOCKERS + 1):
            self.assertTrue(self.event(OverlayAction.CLOSE, str(i), i, 1100+i))
        self.assertIsNone(self.route.advance(1200))
        self.assertTrue(self.route.detach(1, 1201))
        self.assertTrue(self.route.attach(replace(self.report, generation=2), 1202))
        self.assertIs(self.route.advance(1203)[2], Mode.SHARED)

    def test_detach_clears_support_and_rejects_old_event(self):
        self.assertTrue(self.event(OverlayAction.OPEN))
        self.assertTrue(self.route.detach(1, 1002))
        self.assertTrue(self.route.attach(replace(self.report, generation=2), 1003,
                                         overlay_support=Support.SUPPORTED))
        self.assertIs(self.route.overlay_support, Support.SUPPORTED)
        self.assertFalse(self.event(OverlayAction.CLOSE, now=1004))
        self.assertFalse(self.route.physical_overlay_verified)
        self.assertFalse(self.route.expansion_authorized)
        self.assertTrue(self.route.detach(2, 1005))
        self.assertIs(self.route.overlay_support, Support.UNKNOWN)
