"""11.07: accounting conservation and bounded synthetic latency regressions."""
import unittest
from dataclasses import replace
from fractions import Fraction

from latency_managed_route import LatencyManagedRoute
from synthetic_frame_source import Decision
from configuration_validation_model import TrialOutcome
from resolution_model import Resolution
from oem_temporary_overlay import OverlayAction, OverlayEvent
from test_auto_configuration_integration_contract import trial
from test_display_orientation_contract import setup


class LatencyManagementTests(unittest.TestCase):
    def setUp(self):
        self.configure()

    def configure(self, **limits):
        _, d, _, _, self.requests, kw = setup(Resolution(160,90),0)
        self.route = LatencyManagedRoute(**limits)
        c = self.route.coordinator
        self.assertTrue(self.route.attach(d.capabilities,900))
        g,r,m = self.route.propose(901)
        self.assertTrue(self.route.reply(g,r,m,1,902))
        d = replace(d,request_id=r)
        grant = c.n.grant
        self.assertTrue(self.route.observe(grant,(d,),1000))
        p = self.route.assess(self.requests,1000,"fixture",**kw).configuration
        self.kw = dict(kw,trials=(trial(p,TrialOutcome.PASS,capture_id=d.scope.capture_id),))
        self.assertTrue(c.ready(grant,1000,geometry=True,config=True,keyframe=True,touch=True,audio=True))
        self.ticket = c.media
        self.assertTrue(self.route.authorize_source(Decision.ALLOW_FIXTURE,self.ticket,d.scope,
                      self.requests,1000,"fixture",**self.kw))
        a = self.call(self.route.prepare_encoder,1000)
        self.assertIsNotNone(a)
        self.assertTrue(self.route.acknowledge_fixture(a,True,self.ticket,self.requests,1001,"fixture",**self.kw))
        self.assertTrue(self.call(self.route.open_buffer,1001))

    def call(self, method, now, **changes):
        return method(self.ticket,self.requests,now,"fixture",**{**self.kw,**changes})

    def put(self, now):
        self.assertTrue(self.call(self.route.produce,now))

    def take(self, now):
        return self.call(self.route.consume,now)

    def present(self, item, now):
        return self.route.present_fixture(item,self.ticket,self.requests,now,"fixture",**self.kw)

    def snapshot(self):
        s=self.route.latency_snapshot
        self.assertTrue(s.accounted)
        self.assertFalse(s.physical_latency_verified)
        return s

    def test_empty_metrics_are_not_zero_latency(self):
        s=self.snapshot()
        self.assertEqual(s.sample_count,0)
        self.assertIsNone(s.mean_presentation_ms)
        self.assertIsNone(s.max_presentation_ms)

    def test_exact_latency_samples(self):
        self.put(1002)
        self.assertIsNotNone(self.present(self.take(1003),1005))
        self.put(1006)
        self.assertIsNotNone(self.present(self.take(1007),1008))
        s=self.snapshot()
        self.assertEqual((s.produced,s.delivered,s.presented,s.sample_count),(2,2,2,2))
        self.assertEqual(s.mean_presentation_ms,Fraction(5,2))
        self.assertEqual(s.max_presentation_ms,3)

    def test_pressure_loss_is_separate(self):
        self.configure(max_frames=2)
        for t in range(1002,1006):
            self.put(t)
        s=self.snapshot()
        self.assertEqual((s.produced,s.queued,s.dropped_pressure),(4,2,2))
        self.assertEqual(s.dropped_latency,0)

    def test_hard_expiry_is_separate(self):
        self.configure(max_age_ms=5,target_age_ms=3)
        self.put(1002)
        self.assertIsNone(self.take(1008))
        s=self.snapshot()
        self.assertEqual(s.dropped_expired,1)
        self.assertEqual(s.dropped_latency,0)

    def test_shed_old_raw_backlog(self):
        self.configure(target_age_ms=4)
        self.put(1002)
        self.put(1003)
        self.put(1008)
        item=self.take(1009)
        self.assertEqual(item.frame.sequence,3)
        s=self.snapshot()
        self.assertEqual((s.dropped_latency,s.dropped_pressure,s.dropped_expired),(2,0,0))
        self.assertEqual(s.pending_delivery,1)

    def test_exact_target_boundary_preserves_fifo(self):
        self.configure(target_age_ms=4)
        self.put(1002)
        self.put(1003)
        self.assertEqual(self.take(1006).frame.sequence,1)
        self.assertEqual(self.snapshot().dropped_latency,0)

    def test_keep_last_unexpired_frame(self):
        self.configure(target_age_ms=2)
        self.put(1002)
        self.assertEqual(self.take(1008).frame.sequence,1)
        self.assertEqual(self.snapshot().dropped_latency,0)

    def test_unacknowledged_delivery_replaced(self):
        self.put(1002)
        old=self.take(1003)
        self.put(1004)
        new=self.take(1005)
        self.assertIsNotNone(self.present(new,1006))
        s=self.snapshot()
        self.assertEqual((s.abandoned_delivery,s.presented),(1,1))
        self.assertIsNone(self.present(old,1007))
        self.assertEqual(self.snapshot().abandoned_delivery,1)

    def test_forged_delivery_counts_abandonment(self):
        self.put(1002)
        item=self.take(1003)
        self.assertIsNone(self.present(replace(item),1004))
        s=self.snapshot()
        self.assertEqual((s.abandoned_delivery,s.presented),(1,0))

    def test_close_accounts_queue_and_pending(self):
        self.put(1002)
        self.take(1003)
        self.put(1004)
        self.route.close_buffer()
        s=self.snapshot()
        self.assertEqual((s.discarded_queue,s.abandoned_delivery,s.queued),(1,1,0))
        self.route.close_buffer()
        self.assertEqual(self.snapshot(),s)

    def test_oem_invalidates_without_counting_physical_loss(self):
        self.put(1002)
        self.take(1003)
        self.put(1004)
        self.assertTrue(self.route.receive_overlay(OverlayEvent(1,"menu",1,OverlayAction.OPEN),1005))
        self.assertIsNone(self.take(1006))
        s=self.snapshot()
        self.assertEqual((s.discarded_queue,s.abandoned_delivery),(1,1))

    def test_revocation_at_presentation_accounts_once(self):
        self.put(1002)
        item=self.take(1003)
        self.route.revoke_source()
        self.assertIsNone(self.present(item,1004))
        self.assertEqual(self.snapshot().abandoned_delivery,1)
        self.assertIsNone(self.present(item,1005))
        self.assertEqual(self.snapshot().abandoned_delivery,1)

    def test_invalid_clock_closes_queue(self):
        self.put(1004)
        self.assertIsNone(self.take(1003))
        self.assertEqual(self.snapshot().discarded_queue,1)

    def test_reopen_starts_new_epoch(self):
        self.put(1002)
        self.assertTrue(self.call(self.route.open_buffer,1003))
        self.assertEqual(self.snapshot().produced,0)

    def test_sample_window_is_bounded(self):
        # Refresh explicit fixture evidence for the deterministic time sequence.
        for i in range(70):
            t=1002+i*3
            self.kw["resource_samples"]=(replace(self.kw["resource_samples"][0],sampled_ms=t),)
            self.kw["trials"]=(replace(self.kw["trials"][0],sampled_ms=t),)
            self.put(t)
            self.assertIsNotNone(self.present(self.take(t+1),t+2))
        s=self.snapshot()
        self.assertEqual((s.presented,s.sample_count,s.mean_presentation_ms),(70,64,2))

    def test_invalid_target_limits(self):
        for kw in (dict(target_age_ms=0),dict(target_age_ms=True),
                   dict(target_age_ms=101),dict(max_age_ms=2,target_age_ms=3)):
            with self.subTest(kw=kw),self.assertRaises(ValueError):
                LatencyManagedRoute(**kw)
