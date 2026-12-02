"""11.04: exact frame-bound synthetic point mapping and invalidation."""
import unittest
from dataclasses import replace

from frame_bound_touch_route import FrameBoundTouchRoute
from synthetic_frame_source import Decision
from oem_temporary_overlay import OverlayAction, OverlayEvent
from configuration_validation_model import TrialOutcome
from resolution_model import Resolution
from test_auto_configuration_integration_contract import trial
from test_display_orientation_contract import setup


class FrameBoundTouchTests(unittest.TestCase):
    def setUp(self):
        self.configure()

    def configure(self, rotation=0, viewport=None, **limits):
        _, d, _, _, self.requests, kw = setup(Resolution(160,90), rotation, viewport)
        self.route = FrameBoundTouchRoute(**limits)
        c = self.route.coordinator
        self.assertTrue(self.route.attach(d.capabilities,900))
        g,r,m = self.route.propose(901)
        self.assertTrue(self.route.reply(g,r,m,1,902))
        self.d = replace(d,request_id=r)
        grant = c.n.grant
        self.assertTrue(self.route.observe(grant,(self.d,),1000))
        plan = self.route.assess(self.requests,1000,"fixture",**kw).configuration
        self.kw = dict(kw,trials=(trial(plan,TrialOutcome.PASS,capture_id=self.d.scope.capture_id),))
        self.assertTrue(c.ready(grant,1000,geometry=True,config=True,keyframe=True,touch=True,audio=True))
        self.ticket = c.media
        self.assertTrue(self.route.authorize_source(Decision.ALLOW_FIXTURE,self.ticket,
            self.d.scope,self.requests,1000,"fixture",**self.kw))
        a = self.call(self.route.prepare_encoder,1000)
        self.assertIsNotNone(a)
        self.assertTrue(self.route.acknowledge_fixture(a,True,self.ticket,self.requests,1001,"fixture",**self.kw))
        self.assertTrue(self.call(self.route.open_buffer,1001))

    def call(self, method, now, **changes):
        return method(self.ticket,self.requests,now,"fixture",**dict(self.kw,**changes))

    def deliver(self, now=1002):
        self.assertTrue(self.call(self.route.produce,now))
        item = self.call(self.route.consume,now)
        self.assertIsNotNone(item)
        return item

    def present(self, item, now=1003):
        return self.route.present_fixture(item,self.ticket,self.requests,now,"fixture",**self.kw)

    def receipt(self):
        r = self.present(self.deliver())
        self.assertIsNotNone(r)
        return r

    def point(self, r, now=1004, x=None, y=None, **changes):
        area = r.layout.content
        return self.route.map_display_point(r,area.x if x is None else x,
            area.y if y is None else y,self.ticket,self.requests,now,"fixture",
            **dict(self.kw,**changes))

    def test_four_rotations_exact_corners(self):
        for rotation, expected in ((0,(0,0)),(90,(0,89)),(180,(159,89)),(270,(159,0))):
            with self.subTest(rotation=rotation):
                self.configure(rotation)
                r = self.receipt()
                self.assertEqual(self.point(r),expected)
                self.assertFalse(r.physical_display_verified)
                self.assertFalse(r.input_authorized)

    def test_scaled_pixel_centers(self):
        self.configure(viewport=Resolution(320,180))
        r = self.receipt()
        area = r.layout.content
        self.assertEqual(self.point(r,x=area.x+2,y=area.y+2),(1,1))
        self.assertEqual(self.point(r,x=area.right-1,y=area.bottom-1),(159,89))

    def test_letterbox_reserved_and_outside(self):
        self.configure(viewport=Resolution(210,90))
        r = self.receipt()
        area = r.layout.content
        for x,y in ((area.x-1,area.y),(area.right,area.y),(area.x,0),
                    (area.x,area.bottom),(True,area.y),(area.x,1.5)):
            self.assertIsNone(self.point(r,x=x,y=y))
        self.assertEqual(self.point(r),(0,0))

    def test_no_presentation_no_mapping(self):
        item = self.deliver()
        self.assertIsNone(self.route.map_display_point(None,10,10,self.ticket,
            self.requests,1003,"fixture",**self.kw))
        self.assertIsNotNone(self.present(item))

    def test_equal_delivery_is_not_owned(self):
        item = self.deliver()
        self.assertIsNone(self.present(replace(item)))
        self.assertIsNone(self.present(item))

    def test_equal_receipt_is_not_owned(self):
        r = self.receipt()
        self.assertIsNone(self.point(replace(r)))
        self.assertEqual(self.point(r),(0,0))

    def test_presentation_replay_cannot_restore(self):
        item = self.deliver()
        r = self.present(item)
        self.assertIsNotNone(r)
        self.assertIsNone(self.present(item))
        self.assertIsNone(self.point(r))

    def test_new_delivery_invalidates_previous_receipt(self):
        old = self.receipt()
        item = self.deliver(1004)
        self.assertIsNone(self.point(old,1004))
        new = self.present(item,1005)
        self.assertIsNotNone(new)
        self.assertIsNone(self.point(old,1006))
        self.assertEqual(self.point(new,1006),(0,0))

    def test_new_production_without_delivery_preserves_receipt(self):
        r = self.receipt()
        self.assertTrue(self.call(self.route.produce,1004))
        self.assertEqual(self.point(r,1005),(0,0))

    def test_exact_age_boundary(self):
        self.configure(max_age_ms=3)
        r = self.receipt()
        self.assertEqual(self.point(r,1005),(0,0))
        self.assertIsNone(self.point(r,1006))

    def test_stale_delivery_rejected(self):
        self.configure(max_age_ms=2)
        item = self.deliver()
        self.assertIsNone(self.present(item,1005))

    def test_oem_revokes_receipt(self):
        r = self.receipt()
        self.assertTrue(self.route.receive_overlay(OverlayEvent(1,"menu",1,OverlayAction.OPEN),1004))
        self.assertIsNone(self.point(r,1004))
        self.assertTrue(self.route.receive_overlay(OverlayEvent(1,"menu",1,OverlayAction.CLOSE),1005))
        self.assertIsNone(self.point(r,1005))

    def test_reauthorization_revokes_receipt(self):
        r = self.receipt()
        self.assertTrue(self.route.authorize_source(Decision.ALLOW_FIXTURE,self.ticket,
            self.d.scope,self.requests,1004,"fixture",**self.kw))
        self.assertIsNone(self.point(r,1005))

    def test_detach_revokes_receipt(self):
        r = self.receipt()
        self.assertTrue(self.route.detach(1,1004))
        self.assertIsNone(self.point(r,1004))

    def test_evidence_failure_and_clock_regression(self):
        r = self.receipt()
        self.assertIsNone(self.point(r,1004,resource_samples=()))
        self.assertIsNone(self.point(r,1005))
        self.configure()
        r = self.receipt()
        self.assertEqual(self.point(r,1005),(0,0))
        self.assertIsNone(self.point(r,1004))
        self.assertIsNone(self.point(r,1006))

    def test_buffer_reopen_invalidates_receipt(self):
        r = self.receipt()
        self.assertTrue(self.call(self.route.open_buffer,1004))
        self.assertIsNone(self.point(r,1005))
