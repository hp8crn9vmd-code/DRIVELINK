"""11.01: synthetic frame source consent and current evidence boundaries."""
import unittest
from dataclasses import replace

from synthetic_frame_source import SyntheticFrameRoute, Decision
from oem_temporary_overlay import OverlayAction, OverlayEvent
from configuration_validation_model import TrialOutcome
from resolution_model import Resolution
from test_auto_configuration_integration_contract import trial
from test_display_orientation_contract import setup


class SyntheticFrameTests(unittest.TestCase):
    def setUp(self):
        _, self.d, _, _, self.requests, self.kw = setup(Resolution(160, 90), 0)
        self.route = SyntheticFrameRoute()
        self.c = self.route.coordinator
        self.assertTrue(self.route.attach(self.d.capabilities, 900))
        g, r, m = self.route.propose(901)
        self.assertTrue(self.route.reply(g, r, m, 1, 902))
        self.grant = self.c.n.grant
        self.d = replace(self.d, request_id=r)
        self.assertTrue(self.route.observe(self.grant, (self.d,), 1000))
        plan = self.route.assess(self.requests, 1000, "fixture", **self.kw).configuration
        passed = trial(plan, TrialOutcome.PASS, capture_id=self.d.scope.capture_id)
        self.kw = dict(self.kw, trials=(passed,))
        self.assertTrue(self.c.ready(self.grant, 1000, geometry=True, config=True,
                                     keyframe=True, touch=True, audio=True))
        self.ticket = self.c.media

    def authorize(self, decision=Decision.ALLOW_FIXTURE, ticket=None, scope=None, **changes):
        return self.route.authorize_source(decision, self.ticket if ticket is None else ticket,
            self.d.scope if scope is None else scope, self.requests, 1000, "fixture",
            **dict(self.kw, **changes))

    def frame(self, now=1001, ticket=None, stream="fixture", **changes):
        return self.route.frame(self.ticket if ticket is None else ticket,
            self.requests, now, stream, **dict(self.kw, **changes))

    def test_no_consent_no_frame(self):
        self.assertIsNone(self.frame())
        self.assertFalse(self.route.real_capture_authorized)

    def test_deterministic_bounded_rgb(self):
        self.assertTrue(self.authorize())
        first = self.frame()
        second = self.frame(1002)
        self.assertEqual((first.width, first.height, first.sequence), (160, 90, 1))
        self.assertEqual(first.rgb24, bytes((1,64,192)) * 14400)
        self.assertEqual(second.rgb24, bytes((2,64,192)) * 14400)
        self.assertFalse(self.route.real_capture_authorized)

    def test_deny_clears_previous_permission(self):
        self.assertTrue(self.authorize())
        self.assertFalse(self.authorize(Decision.DENY))
        self.assertIsNone(self.frame())

    def test_explicit_revocation(self):
        self.assertTrue(self.authorize())
        self.route.revoke_source()
        self.assertIsNone(self.frame())

    def test_equal_ticket_not_authority(self):
        fake = tuple(list(self.ticket))
        self.assertEqual(fake, self.ticket)
        self.assertFalse(self.authorize(ticket=fake))
        self.assertTrue(self.authorize())
        self.assertIsNone(self.frame(ticket=fake))
        self.assertIsNone(self.frame(1002))

    def test_wrong_scope_rejected(self):
        self.assertFalse(self.authorize(scope=replace(self.d.scope, capture_id="f"*32)))
        self.assertIsNone(self.frame())

    def test_missing_trial_revokes(self):
        self.assertTrue(self.authorize())
        self.assertIsNone(self.frame(trials=()))
        self.assertIsNone(self.frame(1002))

    def test_missing_resources_revokes(self):
        self.assertTrue(self.authorize())
        self.assertIsNone(self.frame(resource_samples=()))
        self.assertIsNone(self.frame(1002))

    def test_oem_preemption_revokes(self):
        self.assertTrue(self.authorize())
        self.assertTrue(self.route.receive_overlay(OverlayEvent(1,"menu",1,OverlayAction.OPEN),1001))
        self.assertIsNone(self.frame(1002))
        self.assertTrue(self.route.receive_overlay(OverlayEvent(1,"menu",1,OverlayAction.CLOSE),1003))
        self.assertIsNone(self.frame(1004))

    def test_detach_revokes(self):
        self.assertTrue(self.authorize())
        self.assertTrue(self.route.detach(1, 1001))
        self.assertIsNone(self.frame(1002))

    def test_stale_timestamp_revokes(self):
        self.assertTrue(self.authorize())
        self.assertIsNone(self.frame(999))
        self.assertIsNone(self.frame(1002))

    def test_duplicate_frame_time_revokes(self):
        self.assertTrue(self.authorize())
        self.assertIsNotNone(self.frame())
        self.assertIsNone(self.frame())
        self.assertIsNone(self.frame(1002))

    def test_wrong_stream_revokes(self):
        self.assertTrue(self.authorize())
        self.assertIsNone(self.frame(stream="other"))
        self.assertIsNone(self.frame(1002))

    def test_invalid_decision_clears_lease(self):
        self.assertTrue(self.authorize())
        with self.assertRaises(ValueError):
            self.authorize(True)
        self.assertIsNone(self.frame())
