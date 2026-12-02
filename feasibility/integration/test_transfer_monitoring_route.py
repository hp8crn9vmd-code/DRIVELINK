"""12.02: scoped directional transfer windows and missing evidence."""
import unittest
from dataclasses import replace
from fractions import Fraction

from transfer_monitoring_route import TransferMonitoringRoute
from transfer_throughput_model import TransferSample, Direction
from discovery_evidence_model import Status
from synthetic_frame_source import Decision
from configuration_validation_model import TrialOutcome
from resolution_model import Resolution
from oem_temporary_overlay import OverlayEvent, OverlayAction
from test_auto_configuration_integration_contract import trial
from test_display_orientation_contract import setup

OUT = Direction.PHONE_TO_RECEIVER
IN = Direction.RECEIVER_TO_PHONE


class TransferMonitoringTests(unittest.TestCase):
    def setUp(self):
        _,d,_,_,self.requests,kw=setup(Resolution(160,90),0)
        self.route=TransferMonitoringRoute(min_window_ms=4,max_window_ms=20)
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
        w=self.call(self.route.begin_transfer_window,now)
        self.assertIsNotNone(w)
        return w

    def sample(self,direction=OUT,**changes):
        return TransferSample(**{"generation":1,"direction":direction,"stream":"fixture",
            "start_ms":1001,"end_ms":1011,"transferred_bytes":1000,"payload_bytes":800,**changes})

    def finish(self,w,samples=(),now=1011,**changes):
        return self.route.finish_transfer_window(w,self.ticket,self.requests,now,"fixture",
            samples=samples,**{**self.kw,**changes})

    def test_exact_directional_rates_and_no_capacity_claim(self):
        w=self.begin()
        result=self.finish(w,(self.sample(),self.sample(IN,transferred_bytes=200,payload_bytes=100)))
        self.assertIsNotNone(result)
        a=result.analysis
        self.assertEqual(a.phone_to_receiver.transferred_bps.value,800000)
        self.assertEqual(a.phone_to_receiver.payload_bps.value,640000)
        self.assertEqual(a.phone_to_receiver.payload_fraction.value,Fraction(4,5))
        self.assertEqual(a.receiver_to_phone.transferred_bps.value,160000)
        self.assertIs(a.physical_link_capacity.status,Status.UNAVAILABLE)
        self.assertFalse(result.physical_usb_verified)
        self.assertFalse(result.optimization_authorized)

    def test_missing_direction_and_payload_remain_unknown(self):
        w=self.begin()
        a=self.finish(w,(self.sample(payload_bytes=None),)).analysis
        self.assertIs(a.phone_to_receiver.payload_bps.status,Status.UNAVAILABLE)
        self.assertIs(a.receiver_to_phone.transferred_bps.status,Status.UNAVAILABLE)

    def test_empty_observation_not_zero(self):
        a=self.finish(self.begin()).analysis
        self.assertIs(a.phone_to_receiver.transferred_bps.status,Status.UNAVAILABLE)

    def test_explicit_zero_distinct_from_unknown(self):
        a=self.finish(self.begin(),(self.sample(transferred_bytes=0,payload_bytes=0),)).analysis
        self.assertEqual(a.phone_to_receiver.transferred_bps.value,0)
        self.assertIs(a.phone_to_receiver.payload_fraction.status,Status.UNAVAILABLE)

    def test_duplicate_and_conflicting_reports(self):
        s=self.sample()
        a=self.finish(self.begin(),(s,s)).analysis
        self.assertEqual(a.phone_to_receiver.transferred_bps.value,800000)
        w=self.begin(1012)
        s=self.sample(start_ms=1012,end_ms=1022)
        a=self.finish(w,(s,replace(s,payload_bytes=700)),1022).analysis
        self.assertIs(a.phone_to_receiver.payload_bps.status,Status.CONFLICT)

    def test_foreign_or_misaligned_batch_rejected(self):
        for change in (dict(generation=2),dict(stream="other"),dict(start_ms=1002),dict(end_ms=1012)):
            with self.subTest(change=change):
                self.setUp()
                w=self.begin()
                self.assertIsNone(self.finish(w,(self.sample(),self.sample(IN,**change))))
                self.assertIsNone(self.finish(w,(self.sample(),)))

    def test_forged_token_and_replay_rejected(self):
        w=self.begin()
        self.assertIsNone(self.finish(replace(w),(self.sample(),)))
        self.assertIsNone(self.finish(w,(self.sample(),)))

    def test_new_window_replaces_old_token(self):
        old=self.begin()
        new=self.begin(1002)
        self.assertIsNone(self.finish(old,(self.sample(),)))
        self.assertIsNone(self.finish(new,(self.sample(start_ms=1002),)))

    def test_exact_minimum_and_maximum_windows(self):
        w=self.begin()
        self.assertIsNotNone(self.finish(w,(self.sample(end_ms=1005),),1005))
        w=self.begin(1006)
        self.assertIsNotNone(self.finish(w,(self.sample(start_ms=1006,end_ms=1026),),1026))

    def test_short_and_long_windows_rejected(self):
        for now in (1004,1022):
            with self.subTest(now=now):
                self.setUp()
                self.assertIsNone(self.finish(self.begin(),(),now))

    def test_raw_frame_production_not_transfer_evidence(self):
        w=self.begin()
        self.assertTrue(self.call(self.route.produce,1002))
        self.assertIsNotNone(self.call(self.route.consume,1003))
        a=self.finish(w).analysis
        self.assertIs(a.phone_to_receiver.transferred_bps.status,Status.UNAVAILABLE)

    def test_reopen_invalidates_window(self):
        w=self.begin()
        self.assertTrue(self.call(self.route.open_buffer,1003))
        self.assertIsNone(self.finish(w,(self.sample(),)))

    def test_oem_and_detach_invalidate(self):
        w=self.begin()
        self.assertTrue(self.route.receive_overlay(OverlayEvent(1,"menu",1,OverlayAction.OPEN),1003))
        self.assertIsNone(self.finish(w,(self.sample(),)))
        self.setUp()
        w=self.begin()
        self.assertTrue(self.route.detach(1,1003))
        self.assertIsNone(self.finish(w,(self.sample(),)))

    def test_missing_current_evidence_denies(self):
        self.assertIsNone(self.finish(self.begin(),(self.sample(),),resource_samples=()))

    def test_invalid_batch_consumes_window(self):
        w=self.begin()
        with self.assertRaises(ValueError):
            self.finish(w,(self.sample(),)*65)
        self.assertIsNone(self.finish(w,(self.sample(),)))

    def test_stop_and_stale_clock(self):
        w=self.begin()
        self.route.stop_transfer_monitor()
        self.assertIsNone(self.finish(w))
        self.setUp()
        w=self.begin(1005)
        self.assertIsNone(self.finish(w,(),1004))
