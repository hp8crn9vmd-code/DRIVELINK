"""12.05: aligned evidence, advisory-only exact bitrate changes."""
import unittest
from dataclasses import replace

from dynamic_bitrate_route import DynamicBitrateRoute, Advice
from synthetic_frame_source import Decision
from configuration_validation_model import TrialOutcome
from resolution_model import Resolution
from resource_monitoring_route import ResourceTelemetry
from transfer_throughput_model import TransferSample, Direction
from oem_temporary_overlay import OverlayEvent, OverlayAction
from test_auto_configuration_integration_contract import trial
from test_display_orientation_contract import setup


class DynamicBitrateTests(unittest.TestCase):
    def setUp(self):
        _,d,_,_,self.requests,kw=setup(Resolution(160,90),0)
        self.route=DynamicBitrateRoute(min_window_ms=4,max_window_ms=20,target_age_ms=5)
        c=self.route.coordinator
        self.assertTrue(self.route.attach(d.capabilities,900))
        g,r,m=self.route.propose(901)
        self.assertTrue(self.route.reply(g,r,m,1,902))
        self.d=replace(d,request_id=r)
        grant=c.n.grant
        self.assertTrue(self.route.observe(grant,(self.d,),1000))
        self.plan=self.route.assess(self.requests,1000,"fixture",**kw).configuration
        self.kw=dict(kw,trials=(trial(self.plan,TrialOutcome.PASS,capture_id=self.d.scope.capture_id),))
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

    def begin(self):
        w=self.call(self.route.begin_optimization,1001)
        self.assertIsNotNone(w)
        return w

    def cycle(self,now,delay=1):
        self.assertTrue(self.call(self.route.produce,now))
        item=self.call(self.route.consume,now)
        self.assertIsNotNone(item)
        self.assertIsNotNone(self.route.present_fixture(item,self.ticket,self.requests,
            now+delay,"fixture",**self.kw))

    def ready(self,delay=1):
        w=self.begin()
        self.cycle(1002,delay)
        self.cycle(1008)
        return w

    def core(self,**changes):
        return replace(self.kw["resource_samples"][0],**{"sampled_ms":1010,**changes})

    def extra(self,**changes):
        return ResourceTelemetry(**{"generation":1,"stream":"fixture","sampled_ms":1010,
            "cpu_permille":250,"process_memory_bytes":123456,"battery_temperature_millic":35000,
            "device_power_mw":1200,**changes})

    def sample(self,**changes):
        return TransferSample(**{"generation":1,"direction":Direction.PHONE_TO_RECEIVER,
            "stream":"fixture","start_ms":1001,"end_ms":1011,"transferred_bytes":1000,
            "payload_bytes":800,**changes})

    def finish(self,w,*,samples=None,telemetry=None,**changes):
        return self.route.finish_optimization(w,self.ticket,self.requests,1011,"fixture",
            samples=(self.sample(),) if samples is None else samples,
            telemetry=(self.extra(),) if telemetry is None else telemetry,
            **{**self.kw,"resource_samples":(self.core(),),**changes})

    def assert_lower(self,result,reason):
        self.assertIs(result.state,Advice.LOWER)
        self.assertIn(reason,result.reasons)
        self.assertEqual(result.proposed,replace(self.plan,request=replace(self.plan.request,bitrate=1000000)))
        self.assertTrue(result.requires_trial)
        self.assertIsNone(result.applied_configuration)
        self.assertFalse(result.optimization_authorized)
        self.assertTrue(self.route.coordinator.allowed(self.ticket))
        self.assertEqual(self.route._active_encoder[0].plan,self.plan)

    def test_healthy_hold_no_upgrade(self):
        x=self.finish(self.ready())
        self.assertIs(x.state,Advice.HOLD)
        self.assertIsNone(x.proposed)

    def test_cpu_pressure_one_exact_lower_step(self):
        self.assert_lower(self.finish(self.ready(),telemetry=(self.extra(cpu_permille=800),)),
                          "cpu-pressure")

    def test_thermal_pressure_below_stop_threshold(self):
        self.assert_lower(self.finish(self.ready(),resource_samples=(self.core(thermal_status=2),)),
                          "thermal-pressure")

    def test_memory_pressure_below_stop_threshold(self):
        self.assert_lower(self.finish(self.ready(),resource_samples=(self.core(available_bytes=1000000),)),
                          "memory-pressure")

    def test_latency_pressure(self):
        self.assert_lower(self.finish(self.ready(delay=5)),"fixture-latency")

    def test_thermal_gate_blocks_not_adapts(self):
        x=self.finish(self.ready(),resource_samples=(self.core(thermal_status=3),))
        self.assertIs(x.state,Advice.BLOCKED)
        self.assertIsNone(x.proposed)
        self.assertFalse(self.route.coordinator.allowed(self.ticket))

    def test_low_observed_transfer_alone_not_capacity(self):
        x=self.finish(self.ready(),samples=(self.sample(transferred_bytes=1,payload_bytes=1),))
        self.assertIs(x.state,Advice.HOLD)

    def test_missing_transfer_is_unknown(self):
        self.assertIs(self.finish(self.ready(),samples=()).state,Advice.UNKNOWN)

    def test_zero_payload_is_unknown(self):
        self.assertIs(self.finish(self.ready(),samples=(self.sample(payload_bytes=0),)).state,Advice.UNKNOWN)

    def test_missing_cpu_is_unknown(self):
        self.assertIs(self.finish(self.ready(),telemetry=(self.extra(cpu_permille=None),)).state,Advice.UNKNOWN)

    def test_insufficient_presentations_is_unknown(self):
        w=self.begin()
        self.cycle(1002)
        self.assertIs(self.finish(w).state,Advice.UNKNOWN)

    def test_conflicting_transfer_is_unknown(self):
        x=self.finish(self.ready(),samples=(self.sample(),self.sample(payload_bytes=700)))
        self.assertIs(x.state,Advice.UNKNOWN)

    def test_failed_lower_candidate_is_not_proposed(self):
        lower=replace(self.plan,request=replace(self.plan.request,bitrate=1000000))
        x=self.finish(self.ready(),telemetry=(self.extra(cpu_permille=900),),
            trials=self.kw["trials"]+(trial(lower,TrialOutcome.FAIL,capture_id=self.d.scope.capture_id),))
        self.assertIs(x.state,Advice.NO_CANDIDATE)
        self.assertIsNone(x.proposed)

    def test_token_identity_and_replay(self):
        w=self.ready()
        self.assertIsNone(self.finish(replace(w)))
        self.assertIsNone(self.finish(w))

    def test_oem_preemption_rejects_observation(self):
        w=self.ready()
        self.assertTrue(self.route.receive_overlay(OverlayEvent(1,"menu",1,OverlayAction.OPEN),1010))
        x=self.finish(w)
        self.assertTrue(x is None or x.state is Advice.UNKNOWN)

    def test_independent_monitor_replacement_invalidates_bundle(self):
        w=self.ready()
        self.assertIsNotNone(self.call(self.route.begin_transfer_window,1010))
        self.assertIsNone(self.finish(w))

    def test_rejected_supplemental_with_core_pressure_reports_blocked(self):
        for pressure in (dict(low_memory=True),dict(thermal_status=3)):
            for foreign in (dict(generation=2),dict(stream="other"),dict(sampled_ms=1011)):
                with self.subTest(pressure=pressure,foreign=foreign):
                    self.setUp()
                    result=self.finish(self.ready(),telemetry=(self.extra(**foreign),),
                        resource_samples=(self.core(**pressure),))
                    self.assertIs(result.state,Advice.BLOCKED)
                    self.assertIsNone(result.proposed)
                    self.assertIsNone(result.applied_configuration)
                    self.assertFalse(result.optimization_authorized)
                    self.assertFalse(self.route.coordinator.allowed(self.ticket))
                    self.assertEqual(self.route.stats.queued_bytes,0)
                    self.assertIsNone(self.route._optimization)

    def test_rejected_supplemental_with_healthy_core_reports_unknown(self):
        result=self.finish(self.ready(),telemetry=(self.extra(stream="other"),))
        self.assertIs(result.state,Advice.UNKNOWN)
        self.assertIsNone(result.proposed)
        self.assertTrue(self.route.coordinator.allowed(self.ticket))
        self.assertIsNone(self.route._optimization)

    def test_preexisting_oem_revocation_not_reclassified_as_resource_block(self):
        w=self.ready()
        c=self.route.coordinator
        self.assertTrue(self.route.receive_overlay(OverlayEvent(1,"menu",1,OverlayAction.OPEN),1010))
        self.assertFalse(c.allowed(self.ticket))
        epoch=c.epoch
        blockers=set(c.blockers)
        result=self.finish(w,telemetry=(self.extra(stream="other"),),
                           resource_samples=(self.core(thermal_status=3),))
        if result is not None:
            self.assertIs(result.state,Advice.UNKNOWN)
            self.assertIsNone(result.proposed)
            self.assertFalse(result.optimization_authorized)
        self.assertFalse(c.allowed(self.ticket))
        self.assertEqual(c.epoch,epoch)
        self.assertEqual(c.blockers,blockers)
        self.assertIsNone(self.route._optimization)

    def test_already_revoked_ticket_does_not_emit_new_block(self):
        w=self.ready()
        c=self.route.coordinator
        self.assertTrue(c.fault(1,1010))
        epoch=c.epoch
        result=self.finish(w)
        if result is not None:
            self.assertIs(result.state,Advice.UNKNOWN)
            self.assertIsNone(result.proposed)
        self.assertFalse(c.allowed(self.ticket))
        self.assertEqual(c.epoch,epoch)
