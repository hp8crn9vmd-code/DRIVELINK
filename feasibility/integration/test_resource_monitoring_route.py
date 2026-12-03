"""12.04: exact resource observation scope, pressure and unknown fields."""
import unittest
from dataclasses import replace
from fractions import Fraction

from resource_monitoring_route import ResourceMonitoringRoute, ResourceTelemetry
from synthetic_frame_source import Decision
from configuration_validation_model import TrialOutcome
from discovery_evidence_model import Status
from resolution_model import Resolution
from oem_temporary_overlay import OverlayEvent, OverlayAction
from test_auto_configuration_integration_contract import trial
from test_display_orientation_contract import setup


class ResourceMonitoringTests(unittest.TestCase):
    def setUp(self):
        _,d,_,_,self.requests,kw=setup(Resolution(160,90),0)
        self.route=ResourceMonitoringRoute(min_window_ms=4,max_window_ms=20)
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
        w=self.call(self.route.begin_resource_window,now)
        self.assertIsNotNone(w)
        return w

    def core(self,**changes):
        return replace(self.kw["resource_samples"][0],**{"sampled_ms":1005,**changes})

    def extra(self,**changes):
        return ResourceTelemetry(**{"generation":1,"stream":"fixture","sampled_ms":1005,
            "cpu_permille":250,"process_memory_bytes":123456,"battery_temperature_millic":35000,
            "device_power_mw":1200,**changes})

    def finish(self,w,telemetry=(),now=1011,**changes):
        return self.route.finish_resource_window(w,self.ticket,self.requests,now,"fixture",
            telemetry=telemetry,**{**self.kw,"resource_samples":(self.core(),),**changes})

    def test_current_resource_and_supplemental_snapshot(self):
        t=self.extra()
        x=self.finish(self.begin(),(t,))
        self.assertTrue(x.media_ready)
        self.assertEqual(x.available_memory_fraction,Fraction(1,2))
        self.assertEqual(x.phone.thermal_status.value,0)
        self.assertEqual(x.phone.process_processors.value,4)
        self.assertEqual(x.supplemental,t)
        self.assertFalse(x.physical_resources_verified)
        self.assertFalse(x.optimization_authorized)

    def test_missing_supplemental_stays_unknown(self):
        x=self.finish(self.begin())
        self.assertIsNone(x.supplemental)
        self.assertFalse(x.supplemental_conflict)

    def test_zero_is_distinct_from_missing(self):
        t=self.extra(cpu_permille=0,process_memory_bytes=0,
                     battery_temperature_millic=0,device_power_mw=0)
        x=self.finish(self.begin(),(t,))
        self.assertEqual(x.supplemental.cpu_permille,0)
        self.assertEqual(x.supplemental.device_power_mw,0)

    def test_partial_supplemental_not_imputed(self):
        x=self.finish(self.begin(),(self.extra(cpu_permille=None,device_power_mw=None),))
        self.assertIsNone(x.supplemental.cpu_permille)
        self.assertIsNone(x.supplemental.device_power_mw)

    def test_duplicate_reports_collapse(self):
        t=self.extra()
        self.assertEqual(self.finish(self.begin(),(t,t)).supplemental,t)

    def test_conflicting_reports_not_merged(self):
        a=self.extra()
        x=self.finish(self.begin(),(a,replace(a,cpu_permille=300)))
        self.assertTrue(x.supplemental_conflict)
        self.assertIsNone(x.supplemental)

    def test_foreign_generation_stream_or_time_rejected(self):
        for change in (dict(generation=2),dict(stream="other"),dict(sampled_ms=1006)):
            with self.subTest(change=change):
                self.setUp()
                self.assertIsNone(self.finish(self.begin(),(self.extra(**change),)))

    def test_pre_window_or_future_core_rejected(self):
        for time in (1000,1012):
            with self.subTest(time=time):
                self.setUp()
                self.assertIsNone(self.finish(self.begin(),resource_samples=(self.core(sampled_ms=time),)))

    def test_thermal_pressure_is_diagnostic_and_revokes_media(self):
        w=self.begin()
        x=self.finish(w,resource_samples=(self.core(thermal_status=3),))
        self.assertIsNotNone(x)
        self.assertEqual(x.phone.thermal_status.value,3)
        self.assertFalse(x.media_ready)
        self.assertFalse(self.route.coordinator.allowed(self.ticket))
        self.assertEqual(self.route.stats.queued_bytes,0)

    def test_low_memory_pressure_revokes_media(self):
        x=self.finish(self.begin(),resource_samples=(self.core(low_memory=True),))
        self.assertTrue(x.phone.low_memory.value)
        self.assertFalse(x.media_ready)
        self.assertFalse(self.route.coordinator.allowed(self.ticket))

    def test_conflicting_core_preserves_diagnostic(self):
        x=self.finish(self.begin(),(self.extra(),),resource_samples=(self.core(),self.core(low_memory=True)))
        self.assertTrue(x.phone.resource_conflict)
        self.assertIs(x.phone.thermal_status.status,Status.CONFLICT)
        self.assertIsNone(x.available_memory_fraction)
        self.assertIsNone(x.supplemental)
        self.assertFalse(x.media_ready)

    def test_forged_token_and_replay(self):
        w=self.begin()
        self.assertIsNone(self.finish(replace(w)))
        self.assertIsNone(self.finish(w))

    def test_close_reopen_revokes_window(self):
        w=self.begin()
        self.assertTrue(self.call(self.route.open_buffer,1003))
        self.assertIsNone(self.finish(w))

    def test_oem_detach_and_stale_clock(self):
        w=self.begin()
        self.assertTrue(self.route.receive_overlay(OverlayEvent(1,"menu",1,OverlayAction.OPEN),1003))
        self.assertIsNone(self.finish(w))
        self.setUp()
        w=self.begin()
        self.assertTrue(self.route.detach(1,1003))
        self.assertIsNone(self.finish(w))
        self.setUp()
        w=self.begin(1005)
        self.assertIsNone(self.finish(w,now=1004))

    def test_invalid_supplemental_values_and_batch(self):
        for change in (dict(cpu_permille=True),dict(cpu_permille=1001),dict(process_memory_bytes=-1),
                       dict(battery_temperature_millic=150001),dict(device_power_mw=-1)):
            with self.subTest(change=change),self.assertRaises(ValueError):
                self.extra(**change)
        w=self.begin()
        with self.assertRaises(ValueError):
            self.finish(w,(self.extra(),)*33)
        self.assertIsNone(self.finish(w))

    def test_window_bounds_and_explicit_stop(self):
        self.assertIsNone(self.finish(self.begin(),now=1004))
        self.setUp()
        self.assertIsNone(self.finish(self.begin(),now=1022))
        self.setUp()
        w=self.begin()
        self.route.stop_resource_monitor()
        self.assertIsNone(self.finish(w))

    def test_foreign_supplemental_does_not_mask_current_pressure(self):
        for pressure in (dict(low_memory=True),dict(thermal_status=3)):
            for foreign in (dict(generation=2),dict(stream="other"),dict(sampled_ms=1006)):
                with self.subTest(pressure=pressure,foreign=foreign):
                    self.setUp()
                    self.assertTrue(self.call(self.route.produce,1002))
                    w=self.begin(1003)
                    self.assertIsNone(self.finish(w,(self.extra(**foreign),),
                        resource_samples=(self.core(**pressure),)))
                    self.assertFalse(self.route.coordinator.allowed(self.ticket))
                    self.assertEqual(self.route.stats.queued_bytes,0)
                    self.assertIsNone(self.route._active_encoder)
                    self.assertIsNone(self.route._resource_window)

    def test_foreign_supplemental_with_healthy_core_keeps_media(self):
        w=self.begin()
        self.assertIsNone(self.finish(w,(self.extra(stream="other"),)))
        self.assertTrue(self.route.coordinator.allowed(self.ticket))
        self.assertIsNotNone(self.route._active_encoder)
        self.assertIsNone(self.route._resource_window)
