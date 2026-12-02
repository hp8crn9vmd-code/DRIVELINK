"""12.01: exact window deltas, epoch boundaries and evidence invalidation."""
import unittest
from dataclasses import replace
from fractions import Fraction

from frame_rate_monitoring_route import FrameRateMonitoringRoute
from synthetic_frame_source import Decision
from configuration_validation_model import TrialOutcome
from resolution_model import Resolution
from oem_temporary_overlay import OverlayEvent, OverlayAction
from test_auto_configuration_integration_contract import trial
from test_display_orientation_contract import setup


class FrameRateMonitoringTests(unittest.TestCase):
    def setUp(self):
        self.configure()

    def configure(self, **limits):
        _,d,_,_,self.requests,kw = setup(Resolution(160,90),0)
        self.route = FrameRateMonitoringRoute(**{"min_window_ms":4,"max_window_ms":20,**limits})
        c=self.route.coordinator
        self.assertTrue(self.route.attach(d.capabilities,900))
        g,r,m=self.route.propose(901)
        self.assertTrue(self.route.reply(g,r,m,1,902))
        self.d=replace(d,request_id=r)
        grant=c.n.grant
        self.assertTrue(self.route.observe(grant,(self.d,),1000))
        p=self.route.assess(self.requests,1000,"fixture",**kw).configuration
        self.kw=dict(kw,trials=(trial(p,TrialOutcome.PASS,capture_id=self.d.scope.capture_id),))
        self.assertTrue(c.ready(grant,1000,geometry=True,config=True,keyframe=True,touch=True,audio=True))
        self.ticket=c.media
        self.assertTrue(self.route.authorize_source(Decision.ALLOW_FIXTURE,self.ticket,self.d.scope,
            self.requests,1000,"fixture",**self.kw))
        a=self.call(self.route.prepare_encoder,1000)
        self.assertIsNotNone(a)
        self.assertTrue(self.route.acknowledge_fixture(a,True,self.ticket,self.requests,1001,"fixture",**self.kw))
        self.assertTrue(self.call(self.route.open_buffer,1001))

    def call(self,method,now,**changes):
        return method(self.ticket,self.requests,now,"fixture",**{**self.kw,**changes})

    def begin(self,now=1001):
        self.assertTrue(self.call(self.route.begin_rate_monitor,now))

    def sample(self,now,**changes):
        return self.call(self.route.sample_rate_window,now,**changes)

    def put(self,now):
        self.assertTrue(self.call(self.route.produce,now))

    def take(self,now):
        item=self.call(self.route.consume,now)
        self.assertIsNotNone(item)
        return item

    def present(self,item,now):
        receipt=self.route.present_fixture(item,self.ticket,self.requests,now,"fixture",**self.kw)
        self.assertIsNotNone(receipt)
        return receipt

    def test_no_baseline_unknown(self):
        self.assertIsNone(self.sample(1005))

    def test_requested_and_three_fixture_rates_separate(self):
        self.begin()
        self.put(1002)
        self.present(self.take(1003),1004)
        self.put(1005)
        w=self.sample(1006)
        self.assertEqual((w.produced,w.delivered,w.presented),(2,1,1))
        self.assertEqual((w.produced_fps,w.delivered_fps,w.presented_fps),(400,200,200))
        self.assertEqual(w.requested_fps,60)
        self.assertIsNone(w.actual_encoder_fps)
        self.assertIsNone(w.actual_display_fps)
        self.assertFalse(w.optimization_authorized)

    def test_short_window_keeps_baseline(self):
        self.begin()
        self.put(1002)
        self.assertIsNone(self.sample(1003))
        self.assertIsNone(self.sample(1004))
        w=self.sample(1005)
        self.assertEqual((w.start_ms,w.end_ms,w.produced),(1001,1005,1))

    def test_exact_fraction_and_nonoverlapping_windows(self):
        self.begin()
        self.put(1002)
        w=self.sample(1007)
        self.assertEqual(w.produced_fps,Fraction(500,3))
        w2=self.sample(1011)
        self.assertEqual((w2.start_ms,w2.end_ms,w2.produced),(1007,1011,0))

    def test_valid_idle_window_zero_not_unknown(self):
        self.begin()
        w=self.sample(1005)
        self.assertEqual((w.produced_fps,w.delivered_fps,w.presented_fps),(0,0,0))

    def test_backlog_delivery_can_exceed_production_in_window(self):
        self.put(1002)
        self.begin(1003)
        self.present(self.take(1004),1005)
        w=self.sample(1007)
        self.assertEqual((w.produced,w.delivered,w.presented),(0,1,1))

    def test_exact_maximum_window(self):
        self.begin()
        self.assertEqual(self.sample(1021).duration_ms,20)

    def test_long_window_rebases_without_claim(self):
        self.begin()
        self.put(1002)
        self.assertIsNone(self.sample(1022))
        self.put(1023)
        w=self.sample(1026)
        self.assertEqual((w.start_ms,w.produced),(1022,1))

    def test_explicit_stop_requires_new_baseline(self):
        self.begin()
        self.route.stop_rate_monitor()
        self.assertIsNone(self.sample(1005))

    def test_reopen_invalidates_previous_window(self):
        self.begin()
        self.put(1002)
        self.assertTrue(self.call(self.route.open_buffer,1003))
        self.assertIsNone(self.sample(1007))
        self.begin(1008)
        self.assertEqual(self.sample(1012).produced,0)

    def test_clock_regression_invalidates(self):
        self.begin()
        self.put(1004)
        self.assertIsNone(self.sample(1003))
        self.assertIsNone(self.sample(1008))

    def test_missing_evidence_invalidates(self):
        self.begin()
        self.assertIsNone(self.sample(1005,resource_samples=()))
        self.assertIsNone(self.sample(1006))

    def test_oem_preemption_invalidates(self):
        self.begin()
        self.assertTrue(self.route.receive_overlay(OverlayEvent(1,"menu",1,OverlayAction.OPEN),1003))
        self.assertIsNone(self.sample(1005))
        self.assertTrue(self.route.receive_overlay(OverlayEvent(1,"menu",1,OverlayAction.CLOSE),1006))
        self.assertIsNone(self.sample(1010))

    def test_source_revocation_invalidates(self):
        self.begin()
        self.route.revoke_source()
        self.assertIsNone(self.sample(1005))

    def test_detach_invalidates(self):
        self.begin()
        self.assertTrue(self.route.detach(1,1003))
        self.assertIsNone(self.sample(1005))

    def test_invalid_window_limits(self):
        for kw in (dict(min_window_ms=0),dict(min_window_ms=True),
                   dict(min_window_ms=1001),dict(min_window_ms=10,max_window_ms=9),
                   dict(max_window_ms=10001)):
            with self.subTest(kw=kw),self.assertRaises(ValueError):
                FrameRateMonitoringRoute(**kw)
