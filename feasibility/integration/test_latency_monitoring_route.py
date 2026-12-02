"""12.03: paired presentation timing, independent windows and revocation."""
import unittest
from dataclasses import replace
from fractions import Fraction

from latency_monitoring_route import LatencyMonitoringRoute
from synthetic_frame_source import Decision
from configuration_validation_model import TrialOutcome
from resolution_model import Resolution
from oem_temporary_overlay import OverlayEvent, OverlayAction
from transfer_throughput_model import TransferSample, Direction
from test_auto_configuration_integration_contract import trial
from test_display_orientation_contract import setup


class LatencyMonitoringTests(unittest.TestCase):
    def setUp(self):
        _,d,_,_,self.requests,kw=setup(Resolution(160,90),0)
        self.route=LatencyMonitoringRoute(min_window_ms=4,max_window_ms=20)
        c=self.route.coordinator
        self.assertTrue(self.route.attach(d.capabilities,900))
        g,r,m=self.route.propose(901)
        self.assertTrue(self.route.reply(g,r,m,1,902))
        d=replace(d,request_id=r)
        grant=c.n.grant
        self.assertTrue(self.route.observe(grant,(d,),1000))
        p=self.route.assess(self.requests,1000,"fixture",**kw).configuration
        self.kw=dict(kw,trials=(trial(p,TrialOutcome.PASS,capture_id=d.scope.capture_id),))
        self.assertTrue(c.ready(grant,1000,geometry=True,config=True,keyframe=True,touch=True,audio=True))
        self.ticket=c.media
        self.assertTrue(self.route.authorize_source(Decision.ALLOW_FIXTURE,self.ticket,d.scope,
            self.requests,1000,"fixture",**self.kw))
        a=self.call(self.route.prepare_encoder,1000)
        self.assertIsNotNone(a)
        self.assertTrue(self.route.acknowledge_fixture(a,True,self.ticket,self.requests,1001,"fixture",**self.kw))
        self.assertTrue(self.call(self.route.open_buffer,1001))

    def call(self,method,now,**changes):
        return method(self.ticket,self.requests,now,"fixture",**{**self.kw,**changes})

    def begin(self,now=1001):
        w=self.call(self.route.begin_latency_window,now)
        self.assertIsNotNone(w)
        return w

    def finish(self,w,now=1011,**changes):
        return self.route.finish_latency_window(w,self.ticket,self.requests,now,"fixture",
            **{**self.kw,**changes})

    def put(self,now):
        self.assertTrue(self.call(self.route.produce,now))

    def take(self,now):
        item=self.call(self.route.consume,now)
        self.assertIsNotNone(item)
        return item

    def present(self,item,now):
        return self.route.present_fixture(item,self.ticket,self.requests,now,"fixture",**self.kw)

    def cycle(self,captured,delivered,presented):
        self.put(captured)
        self.assertIsNotNone(self.present(self.take(delivered),presented))

    def test_paired_exact_stage_totals(self):
        w=self.begin()
        self.cycle(1002,1004,1005)
        self.cycle(1006,1007,1010)
        s=self.finish(w)
        self.assertEqual((s.queue_wait.samples,s.delivery_to_presentation.samples,s.total.samples),(2,2,2))
        self.assertEqual(s.queue_wait.mean_ms,Fraction(3,2))
        self.assertEqual(s.delivery_to_presentation.mean_ms,2)
        self.assertEqual(s.total.mean_ms,Fraction(7,2))
        self.assertEqual((s.queue_wait.maximum_ms,s.delivery_to_presentation.maximum_ms,s.total.maximum_ms),(2,3,4))
        self.assertEqual(s.total.total_ms,s.queue_wait.total_ms+s.delivery_to_presentation.total_ms)
        self.assertIsNone(s.actual_usb_latency_ms)
        self.assertIsNone(s.actual_touch_latency_ms)
        self.assertIsNone(s.actual_display_latency_ms)
        self.assertFalse(s.optimization_authorized)

    def test_empty_window_unknown(self):
        s=self.finish(self.begin())
        self.assertEqual(s.total.samples,0)
        self.assertIsNone(s.total.mean_ms)
        self.assertIsNone(s.total.maximum_ms)

    def test_explicit_zero_is_known(self):
        w=self.begin()
        self.cycle(1002,1002,1002)
        s=self.finish(w)
        self.assertEqual((s.total.samples,s.total.mean_ms,s.total.maximum_ms),(1,0,0))

    def test_pre_window_capture_excluded(self):
        self.put(1002)
        w=self.begin(1003)
        self.assertIsNotNone(self.present(self.take(1004),1005))
        self.cycle(1006,1007,1008)
        s=self.finish(w)
        self.assertEqual((s.total.samples,s.excluded_presentations,s.total.mean_ms),(1,1,2))

    def test_pre_window_delivery_excluded(self):
        self.put(1002)
        item=self.take(1003)
        w=self.begin(1004)
        self.assertIsNotNone(self.present(item,1005))
        s=self.finish(w)
        self.assertEqual((s.total.samples,s.excluded_presentations),(0,1))

    def test_failed_ack_and_replay_not_sampled(self):
        w=self.begin()
        self.put(1002)
        item=self.take(1003)
        self.assertIsNone(self.present(replace(item),1004))
        self.assertIsNone(self.present(item,1005))
        self.cycle(1006,1007,1008)
        self.assertEqual(self.finish(w).total.samples,1)

    def test_replaced_delivery_only_counts_success(self):
        w=self.begin()
        self.put(1002)
        old=self.take(1003)
        self.put(1004)
        new=self.take(1005)
        self.assertIsNotNone(self.present(new,1006))
        self.assertIsNone(self.present(old,1007))
        self.assertEqual(self.finish(w).total.samples,1)

    def test_window_single_use_and_identity(self):
        w=self.begin()
        self.assertIsNone(self.finish(replace(w)))
        self.assertIsNone(self.finish(w))

    def test_window_replacement_resets_aggregates(self):
        old=self.begin()
        self.cycle(1002,1003,1004)
        new=self.begin(1005)
        self.cycle(1006,1007,1008)
        self.assertEqual(self.finish(new).total.samples,1)
        self.assertIsNone(self.finish(old))

    def test_short_long_and_exact_bounds(self):
        self.assertIsNone(self.finish(self.begin(),1004))
        self.setUp()
        self.assertIsNotNone(self.finish(self.begin(),1005))
        self.setUp()
        self.assertIsNotNone(self.finish(self.begin(),1021))
        self.setUp()
        self.assertIsNone(self.finish(self.begin(),1022))

    def test_late_presentation_retires_window(self):
        w=self.begin()
        self.cycle(1022,1023,1024)
        self.assertIsNone(self.finish(w,1024))

    def test_buffer_reopen_and_stop(self):
        w=self.begin()
        self.assertTrue(self.call(self.route.open_buffer,1003))
        self.assertIsNone(self.finish(w))
        w=self.begin(1012)
        self.route.stop_latency_monitor()
        self.assertIsNone(self.finish(w,1016))

    def test_oem_and_detach_invalidate(self):
        w=self.begin()
        self.assertTrue(self.route.receive_overlay(OverlayEvent(1,"menu",1,OverlayAction.OPEN),1003))
        self.assertIsNone(self.finish(w))
        self.setUp()
        w=self.begin()
        self.assertTrue(self.route.detach(1,1003))
        self.assertIsNone(self.finish(w))

    def test_stale_clock_and_evidence(self):
        w=self.begin()
        self.put(1004)
        self.assertIsNone(self.finish(w,1003))
        self.setUp()
        self.assertIsNone(self.finish(self.begin(),resource_samples=()))

    def test_revoked_source_invalidates_window(self):
        w=self.begin()
        self.route.revoke_source()
        self.assertIsNone(self.finish(w))

    def test_aligned_frame_rate_transfer_latency_windows(self):
        self.assertTrue(self.call(self.route.begin_rate_monitor,1001))
        transfer=self.call(self.route.begin_transfer_window,1001)
        timing=self.begin()
        self.cycle(1002,1003,1004)
        fps=self.call(self.route.sample_rate_window,1011)
        sample=TransferSample(1,Direction.PHONE_TO_RECEIVER,"fixture",1001,1011,1000,800)
        rate=self.route.finish_transfer_window(transfer,self.ticket,self.requests,1011,"fixture",
            samples=(sample,),**self.kw)
        latency=self.finish(timing)
        self.assertIs(fps.attempt,rate.request.attempt)
        self.assertIs(fps.attempt,latency.request.attempt)
        self.assertEqual((fps.start_ms,fps.end_ms),(latency.request.start_ms,latency.end_ms))
        self.assertEqual((fps.presented,latency.total.samples),(1,1))
        self.assertEqual(rate.analysis.phone_to_receiver.payload_bps.value,640000)
        self.assertFalse(latency.optimization_authorized)
